import json
import re
from enum import Enum
from typing import Annotated, Literal, Self

import geojson
from fastapi_i18n import _
from geojson_pydantic import Feature, FeatureCollection, MultiPolygon, Polygon
from ohsome_filter_to_sql.main import OhsomeFilter, ParserValueError
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    ValidatorFunctionWrapHandler,
    WrapValidator,
    computed_field,
    field_validator,
    model_validator,
)

from ohsome_quality_api.api.request_context import RequestContext, request_context
from ohsome_quality_api.attributes.definitions import AttributeEnum, get_attributes
from ohsome_quality_api.indicators.definitions import get_valid_indicators
from ohsome_quality_api.topics.definitions import TopicEnum
from ohsome_quality_api.utils.helper import snake_to_lower_camel

BPOLYS_EXAMPLE = {
    "type": "FeatureCollection",
    "features": [
        {
            "type": "Feature",
            "geometry": {
                "type": "Polygon",
                "coordinates": [
                    [
                        [8.674092292785645, 49.40427147224242],
                        [8.695850372314453, 49.40427147224242],
                        [8.695850372314453, 49.415552187316095],
                        [8.674092292785645, 49.415552187316095],
                        [8.674092292785645, 49.40427147224242],
                    ]
                ],
            },
            "properties": {},
        }
    ],
}


class BaseConfig(BaseModel):
    model_config = ConfigDict(
        alias_generator=snake_to_lower_camel,
        populate_by_name=True,
        frozen=False,
        extra="forbid",
    )


class BaseRequestContext(BaseModel):
    @property
    def request_context(self) -> RequestContext | None:
        return request_context.get()


FeatureCollection_ = FeatureCollection[Feature[Polygon | MultiPolygon, dict]]


class BaseBpolys(BaseConfig):
    bpolys: FeatureCollection_ = Field(examples=[json.dumps(BPOLYS_EXAMPLE)])

    @field_validator("bpolys")
    @classmethod
    def transform_bpolys(cls, value) -> geojson.FeatureCollection:
        # NOTE: `geojson_pydantic` library is used only for validation and openAPI-spec
        # generation. To avoid refactoring all code the FeatureCollection object of
        # the `geojson` library is still used every else.
        return geojson.loads(value.model_dump_json())


def validate_filter_syntax(value: object, handler: ValidatorFunctionWrapHandler) -> str:
    try:
        return handler(value)
    except ValidationError as exc:
        # Match only the parser's failing fragment, never the whole request.
        # Preserve the original diagnostic for ambiguous or unfamiliar errors.
        match exc.errors():
            case [{"ctx": {"error": ParserValueError() as error}}]:
                diagnostic = str(error)
            case _:
                raise
        if not re.fullmatch(
            r"line \d+:\d+ (?:no viable alternative at input "
            r"'geometry\s*:\s*(?:\w+\s*)?\)?'"
            r"|mismatched input '[^']*' expecting GEOMETRY_TYPE"
            r"|missing GEOMETRY_TYPE at '[^']*')",
            diagnostic,
        ):
            raise
        raise ValueError(
            "Invalid ohsome filter syntax. For geometry, use geometry:point, "
            "geometry:line, geometry:polygon or geometry:collection."
        ) from exc


RequestFilter = Annotated[OhsomeFilter, WrapValidator(validate_filter_syntax)]


class IndicatorRequest(BaseBpolys, BaseRequestContext):
    topic: TopicEnum = Field(
        title="Topic Key",
        alias="topic",
        examples=["buildings", "roads"],
    )
    topic_title: str | None = None
    topic_filter: RequestFilter | None = Field(
        default=None,
        examples=["spring=yes and geometry:point"],
    )
    measure: Literal["count", "length", "area"] | None = Field(
        default=None,
        examples=["count"],
    )
    include_figure: bool = True
    clipped: bool = False

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                # NOTE: json.dumps avoids that keys are ordered by pydantic
                json.dumps(
                    {
                        "topic": "buildings",
                        "bpolys": BPOLYS_EXAMPLE,
                    }
                ),
                json.dumps(
                    {
                        "topic": "custom-topic",
                        "topicTitle": "My very own topic",
                        "topicFilter": "spring=yes and geometry:point",
                        "measure": "count",
                        "bpolys": BPOLYS_EXAMPLE,
                    }
                ),
            ]
        }
    )

    @computed_field
    @property
    def indicator(self) -> str:
        return self.request_context.path_parameters["key"]

    @model_validator(mode="after")
    def validate_custom_topic_has_a_filter_and_title_and_measure(self) -> Self:
        match self.topic.value:
            case "custom-topic":
                if (
                    self.topic_filter is None
                    or self.topic_title is None
                    or self.measure is None
                ):
                    raise ValueError(
                        "Topic filter, topic_title and measure "
                        "are required for custom topic."
                    )
                return self
            case _:
                if (
                    self.topic_filter is not None
                    or self.topic_title is not None
                    or self.measure is not None
                ):
                    raise ValueError(
                        "Topic filter, topic title and measure parameter are only allowed for custom topic."  # noqa
                    )
                return self

    @model_validator(mode="after")
    def validate_indicator_topic_combination(self):
        valid_indicators = get_valid_indicators(self.topic.value)
        if self.indicator not in valid_indicators:
            raise ValueError(
                "Invalid combination of indicator and topic: {} and {}".format(
                    self.indicator,
                    self.topic.value,
                )
            )
        return self


class AttributeCompletenessKeyRequest(IndicatorRequest):
    attribute_keys: list[AttributeEnum] = Field(
        title="Attribute Keys",
        alias="attributes",
        examples=[["height"]],
    )

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                # NOTE: json.dumps avoids that keys are ordered by pydantic
                json.dumps(
                    {
                        "topic": "buildings",
                        "attributes": ["height"],
                        "bpolys": BPOLYS_EXAMPLE,
                    }
                ),
            ]
        }
    )

    @computed_field
    @property
    def indicator(self) -> str:
        return "attribute-completeness"

    @field_validator("attribute_keys")
    @classmethod
    def transform_attributes(cls, value) -> list[str]:
        return [attribute.value for attribute in value]

    @model_validator(mode="after")
    def validate_attributes(self):
        match self.topic.value:
            case "custom-topic":
                raise ValueError(
                    "Custom topics work only with custom attributes. "
                    "Please define a custom attribute by providing attribute filter and title parameters."  # noqa
                )
            case _:
                valid_attributes = tuple(get_attributes()[self.topic.value].keys())
                for attribute in self.attribute_keys:
                    if attribute not in valid_attributes:
                        raise ValueError(
                            "Invalid combination of attribute {} and topic {}. "
                            "Topic {} supports these attributes: {}".format(
                                attribute,
                                self.topic.value,
                                self.topic.value,
                                ", ".join(valid_attributes),
                            )
                        )
                return self


class AttributeCompletenessFilterRequest(IndicatorRequest):
    attribute_filter: RequestFilter = Field(
        title="Attribute Filter",
        description=_("ohsome filter query representing custom attributes."),
        examples=["height=*"],
    )
    attribute_title: str = Field(
        title="Attribute Title",
        description=(
            _("Title describing the attributes represented by the Attribute Filter.")
        ),
        examples=["Height"],
    )

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                # NOTE: json.dumps avoids that keys are ordered by pydantic
                json.dumps(
                    {
                        "topic": "buildings",
                        "attributeTitle": "Height",
                        "attributeFilter": "height=*",
                        "bpolys": BPOLYS_EXAMPLE,
                    }
                ),
            ]
        }
    )

    @computed_field
    @property
    def indicator(self) -> str:
        return "attribute-completeness"


class CorineLandCoverClassLevel1(Enum):
    ARTIFICIAL_AREAS = "1"
    AGRICULTURAL_AREAS = "2"
    FOREST_AND_SEMINATURAL_AREAS = "3"
    WETLANDS = "4"
    WATER_BODIES = "5"


class CorineLandCoverClass(Enum):
    """Corine Land Cover Class Level 2."""

    # TODO: Use more descriptive names
    ARTIFICIAL_AREAS_1 = "11"
    ARTIFICIAL_AREAS_2 = "12"
    ARTIFICIAL_AREAS_3 = "13"
    ARTIFICIAL_AREAS_4 = "14"
    AGRICULTURAL_AREAS_1 = "21"
    AGRICULTURAL_AREAS_2 = "22"
    AGRICULTURAL_AREAS_3 = "23"
    AGRICULTURAL_AREAS_4 = "24"
    FOREST_AND_SEMINATURAL_AREAS_1 = "31"
    FOREST_AND_SEMINATURAL_AREAS_2 = "32"
    FOREST_AND_SEMINATURAL_AREAS_3 = "33"
    WETLANDS_1 = "41"
    WETLANDS_2 = "42"
    WATER_BODIES_1 = "51"
    WATER_BODIES_2 = "52"


class LandCoverThematicAccuracyRequest(IndicatorRequest):
    corine_land_cover_class: CorineLandCoverClass | None = Field(
        default=None,
        title="CORINE Land Cover class",
        description=_(
            "CORINE Land Cover is a pan-European land cover"
            " inventory with thematic classes."
        ),
    )

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                # NOTE: json.dumps avoids that keys are ordered by pydantic
                json.dumps(
                    {
                        "topic": "land-cover",
                        "bpolys": BPOLYS_EXAMPLE,
                    }
                ),
            ]
        }
    )

    @field_validator("corine_land_cover_class", mode="before")
    @classmethod
    def empty_string_to_none(cls, value):
        if value == "":
            return None
        return value

    @computed_field
    @property
    def indicator(self) -> str:
        return "land-cover-thematic-accuracy"


class LandCoverCompletenessRequest(IndicatorRequest):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                # NOTE: json.dumps avoids that keys are ordered by pydantic
                json.dumps(
                    {
                        "topic": "land-cover",
                        "bpolys": BPOLYS_EXAMPLE,
                    }
                ),
            ]
        }
    )

    @computed_field
    @property
    def indicator(self) -> str:
        return "land-cover-completeness"


class RoadsThematicAccuracyRequest(IndicatorRequest):
    attribute: Literal["surface", "oneway", "lanes", "name", "width"] | None = Field(
        default=None,
        title="Attribute",
        description=_("Attribute to compare between DLM and OSM."),
    )

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                # NOTE: json.dumps avoids that keys are ordered by pydantic
                json.dumps(
                    {
                        "topic": "roads",
                        "bpolys": BPOLYS_EXAMPLE,
                    }
                ),
            ]
        }
    )

    @computed_field
    @property
    def indicator(self) -> str:
        return "roads-thematic-accuracy"

    @field_validator("attribute", mode="before")
    @classmethod
    def empty_string_to_none(cls, value):
        if value == "":
            return None
        return value


class BridgesThematicAccuracyRequest(IndicatorRequest):
    attribute: Literal["name", "width", "height", "weight"] | None = Field(
        default=None,
        title="Attribute",
        description=_("Attribute to compare between DLM and OSM."),
    )

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                # NOTE: json.dumps avoids that keys are ordered by pydantic
                json.dumps(
                    {
                        "topic": "bridges_all_ways",
                        "bpolys": BPOLYS_EXAMPLE,
                    }
                ),
            ]
        }
    )

    @computed_field
    @property
    def indicator(self) -> str:
        return "bridges-thematic-accuracy"

    @field_validator("attribute", mode="before")
    @classmethod
    def empty_string_to_none(cls, value):
        if value == "":
            return None
        return value
