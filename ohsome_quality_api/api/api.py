import asyncio
import json
import os
from collections.abc import AsyncIterator
from typing import Any, Union, cast

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.concurrency import asynccontextmanager
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader
from fastapi_i18n import i18n
from pydantic import ValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.status import HTTP_504_GATEWAY_TIMEOUT

from ohsome_quality_api import (
    __author__,
    __email__,
    __title__,
    __version__,
    main,
)
from ohsome_quality_api.api.request_context import set_request_context
from ohsome_quality_api.api.request_models import (
    AttributeCompletenessFilterRequest,
    AttributeCompletenessKeyRequest,
    BridgesThematicAccuracyRequest,
    IndicatorRequest,
    LandCoverCompletenessRequest,
    LandCoverThematicAccuracyRequest,
    RoadsThematicAccuracyRequest,
)
from ohsome_quality_api.api.response_models import (
    AttributeMetadataResponse,
    IndicatorGeoJSONResponse,
    IndicatorJSONResponse,
    IndicatorMetadataCoverageResponse,
    IndicatorMetadataResponse,
    MetadataResponse,
    QualityDimensionMetadataResponse,
    TopicMetadataResponse,
)
from ohsome_quality_api.attributes.definitions import get_attributes, load_attributes
from ohsome_quality_api.config import get_config_value
from ohsome_quality_api.definitions import ATTRIBUTION_URL
from ohsome_quality_api.geodatabase.client import (
    create_pool_for_lifespan,
    set_pool_for_request,
)
from ohsome_quality_api.indicators.definitions import (
    IndicatorEnum,
    IndicatorEnumRequest,
    get_coverage,
    get_indicator,
    get_indicator_metadata,
)
from ohsome_quality_api.quality_dimensions.definitions import (
    QualityDimensionEnum,
    get_quality_dimension,
    get_quality_dimensions,
)
from ohsome_quality_api.topics.definitions import (
    TopicEnum,
    get_topic_preset,
    get_topic_presets,
)
from ohsome_quality_api.utils.exceptions import (
    OhsomeApiError,
)
from ohsome_quality_api.utils.helper import (
    get_project_root,
    json_serialize,
)

MEDIA_TYPE_GEOJSON = "application/geo+json"
MEDIA_TYPE_JSON = "application/json"
MEDIA_TYPE_ANY = "*/*"

STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")

TAGS_METADATA = [
    {"name": "indicator", "description": "Request an Indicator"},
    {"name": "metadata", "description": "Request Metadata"},
]

description = """
Data quality estimations for OpenStreetMap.

[Homepage](https://heigit.org/technology/#osm-data) | [Dashboard](https://ohsome-dashboard.heigit.org)
"""

if "FASTAPI_I18N__LOCALE_DIR" not in os.environ:
    os.environ["FASTAPI_I18N__LOCALE_DIR"] = os.path.join(
        get_project_root(), "ohsome_quality_api/locale"
    )


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    async with create_pool_for_lifespan(app):
        yield


api_key_header_scheme = APIKeyHeader(
    name="authorization",
    scheme_name="API Key",
    description=(
        "Please enter your "
        '<a href="https://account.heigit.org/" target="_blank">API key</a>.'
        "<br><br>"
    ),
    auto_error=False,
)


app = FastAPI(
    root_path=cast(str, get_config_value("root_path")),
    openapi_url="/openapi.json",
    docs_url=get_config_value("docs_url"),
    redoc_url=None,
    title=__title__,
    description=description,
    version=__version__,
    contact={
        "name": __author__,
        "email": __email__,
    },
    openapi_tags=TAGS_METADATA,
    lifespan=lifespan,
    dependencies=[
        Depends(set_pool_for_request),
        Depends(set_request_context),
        Depends(i18n),
    ],
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class TimeoutMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint):
        timeout = float(get_config_value("timeout"))
        try:
            response = await asyncio.wait_for(call_next(request), timeout=timeout)
        except asyncio.TimeoutError:
            return JSONResponse(
                {
                    "error": (
                        f"Request timeout limit of {timeout}s has been exceeded. "
                        f"Try simplifying the GeoJSON geometry or make it smaller, "
                        f"and try again."
                    )
                },
                status_code=HTTP_504_GATEWAY_TIMEOUT,
            )
        return response


app.add_middleware(TimeoutMiddleware)


class CustomJSONResponse(JSONResponse):
    def render(self, content):
        return json.dumps(content, default=json_serialize).encode()


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    _: Request,
    exception: RequestValidationError,
):
    """Exception handler for validation exceptions."""
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content=jsonable_encoder(
            {
                "apiVersion": __version__,
                "type": exception.__class__.__name__,
                "detail": exception.errors(),
            },
        ),
    )


@app.exception_handler(OhsomeApiError)
async def custom_exception_handler(_: Request, exception: OhsomeApiError):
    """Exception handler for custom exceptions."""
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={
            "apiVersion": __version__,
            "type": exception.name,
            "detail": [
                {
                    "msg": exception.message,
                },
            ],
        },
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(_: Request, exception: StarletteHTTPException):
    return JSONResponse(
        status_code=exception.status_code,
        content={
            "apiVersion": __version__,
            "type": exception.__class__.__name__,
            "detail": [
                {
                    "msg": exception.detail,
                },
            ],
        },
    )


def empty_api_response() -> dict:
    return {
        "apiVersion": __version__,
        "attribution": {
            "url": ATTRIBUTION_URL,
        },
    }


@app.post(
    "/indicators/attribute-completeness",
    tags=["indicator"],
    response_model=Union[IndicatorJSONResponse, IndicatorGeoJSONResponse],
    responses={
        200: {
            "content": {
                "*/*": {
                    "schema": {"$ref": "#/components/schemas/IndicatorJSONResponse"}
                },
                "application/json": {
                    "schema": {"$ref": "#/components/schemas/IndicatorJSONResponse"}
                },
                "application/geo+json": {
                    "schema": {"$ref": "#/components/schemas/IndicatorGeoJSONResponse"}
                },
            },
        },
    },
    dependencies=[Depends(api_key_header_scheme)],
)
async def post_attribute_completeness(
    request: Request,
    parameters: AttributeCompletenessKeyRequest | AttributeCompletenessFilterRequest,
) -> Any:
    """Request the Attribute Completeness indicator for your area of interest."""
    return await _post_indicator(request, "attribute-completeness", parameters)


@app.post(
    "/indicators/land-cover-thematic-accuracy",
    tags=["indicator"],
    response_model=Union[IndicatorJSONResponse, IndicatorGeoJSONResponse],
    responses={
        200: {
            "content": {
                "*/*": {
                    "schema": {"$ref": "#/components/schemas/IndicatorJSONResponse"}
                },
                "application/json": {
                    "schema": {"$ref": "#/components/schemas/IndicatorJSONResponse"}
                },
                "application/geo+json": {
                    "schema": {"$ref": "#/components/schemas/IndicatorGeoJSONResponse"}
                },
            },
        },
    },
    dependencies=[Depends(api_key_header_scheme)],
)
async def post_land_cover_thematic_accuracy(
    request: Request, parameters: LandCoverThematicAccuracyRequest
) -> Any:
    """Request the Land Cover Thematic Accuracy indicator for your area of interest."""
    return await _post_indicator(request, "land-cover-thematic-accuracy", parameters)


@app.post(
    "/indicators/land-cover-completeness",
    tags=["indicator"],
    response_model=Union[IndicatorJSONResponse, IndicatorGeoJSONResponse],
    responses={
        200: {
            "content": {
                "*/*": {
                    "schema": {"$ref": "#/components/schemas/IndicatorJSONResponse"}
                },
                "application/json": {
                    "schema": {"$ref": "#/components/schemas/IndicatorJSONResponse"}
                },
                "application/geo+json": {
                    "schema": {"$ref": "#/components/schemas/IndicatorGeoJSONResponse"}
                },
            },
        },
    },
    dependencies=[Depends(api_key_header_scheme)],
)
async def post_land_cover_completeness(
    request: Request, parameters: LandCoverCompletenessRequest
) -> Any:
    """Request the Land Cover Completeness indicator for your area of interest."""
    return await _post_indicator(request, "land-cover-completeness", parameters)


@app.post(
    "/indicators/roads-thematic-accuracy",
    tags=["indicator"],
    response_model=Union[IndicatorJSONResponse, IndicatorGeoJSONResponse],
    responses={
        200: {
            "content": {
                "*/*": {
                    "schema": {"$ref": "#/components/schemas/IndicatorJSONResponse"}
                },
                "application/json": {
                    "schema": {"$ref": "#/components/schemas/IndicatorJSONResponse"}
                },
                "application/geo+json": {
                    "schema": {"$ref": "#/components/schemas/IndicatorGeoJSONResponse"}
                },
            },
        },
    },
    dependencies=[Depends(api_key_header_scheme)],
)
async def post_roads_thematic_accuracy(
    request: Request, parameters: RoadsThematicAccuracyRequest
) -> Any:
    """Request the Roads Thematic Accuracy indicator for your area of interest."""
    return await _post_indicator(request, "roads-thematic-accuracy", parameters)


@app.post(
    "/indicators/bridges-thematic-accuracy",
    tags=["indicator"],
    response_model=Union[IndicatorJSONResponse, IndicatorGeoJSONResponse],
    responses={
        200: {
            "content": {
                "application/json": {
                    "schema": {"$ref": "#/components/schemas/IndicatorJSONResponse"}
                },
                "application/geo+json": {
                    "schema": {"$ref": "#/components/schemas/IndicatorGeoJSONResponse"}
                },
            },
        },
    },
    dependencies=[Depends(api_key_header_scheme)],
)
async def post_bridges_thematic_accuracy(
    request: Request, parameters: BridgesThematicAccuracyRequest
) -> Any:
    """Request the Bridges Thematic Accuracy indicator for your area of interest."""
    return await _post_indicator(request, "bridges-thematic-accuracy", parameters)


@app.post(
    "/indicators/{key}",
    tags=["indicator"],
    response_model=Union[IndicatorJSONResponse, IndicatorGeoJSONResponse],
    responses={
        200: {
            "content": {
                "*/*": {
                    "schema": {"$ref": "#/components/schemas/IndicatorJSONResponse"}
                },
                "application/json": {
                    "schema": {"$ref": "#/components/schemas/IndicatorJSONResponse"}
                },
                "application/geo+json": {
                    "schema": {"$ref": "#/components/schemas/IndicatorGeoJSONResponse"}
                },
            },
        },
    },
    dependencies=[Depends(api_key_header_scheme)],
)
async def post_indicator(
    request: Request, key: IndicatorEnumRequest, parameters: IndicatorRequest
) -> Any:
    """Request an indicator for your area of interest."""
    return await _post_indicator(request, key.value, parameters)


async def _post_indicator(
    request: Request,
    key: str,
    parameters: IndicatorRequest,
) -> Any:
    parameters_ = dict(parameters)
    topic_key = parameters_.pop("topic").value
    topic_filter = parameters_.pop("topic_filter")
    topic_measure = parameters_.pop("measure")
    topic_name = parameters_.pop("topic_title")
    topic = get_topic_preset(topic_key)

    if topic.key == "custom-topic":
        try:
            topic.filter = topic_filter
            topic.aggregation_type = topic_measure
        except ValidationError as error:
            raise RequestValidationError(errors=error.errors()) from error
        topic.name = topic_name

    indicators = await main.create_indicator(key=key, topic=topic, **parameters_)

    if request.headers["accept"] in (MEDIA_TYPE_JSON, MEDIA_TYPE_ANY):
        return {
            "result": [i.as_dict(exclude_label=True) for i in indicators],
            "attribution": {
                "url": ATTRIBUTION_URL,
                "text": indicators[0].attribution(),
            },
        }
    elif request.headers["accept"] == MEDIA_TYPE_GEOJSON:
        return {
            "type": "FeatureCollection",
            "features": [i.as_feature(exclude_label=True) for i in indicators],
            "attribution": {
                "url": ATTRIBUTION_URL,
                "text": indicators[0].attribution(),
            },
        }
    else:
        detail = "Content-Type needs to be either {0}, {1} or {2}".format(
            MEDIA_TYPE_ANY,
            MEDIA_TYPE_JSON,
            MEDIA_TYPE_GEOJSON,
        )
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=detail,
        )


@app.get("/metadata", tags=["metadata"], response_model=MetadataResponse)
async def metadata() -> Any:
    """All metadata."""
    return {
        "result": {
            "topics": get_topic_presets(),
            "quality_dimensions": get_quality_dimensions(),
            "indicators": get_indicator_metadata(),
            "attributes": get_attributes(),
        }
    }


@app.get("/metadata/topics", tags=["metadata"], response_model=TopicMetadataResponse)
async def metadata_topic() -> Any:
    """Get topics."""
    return {"result": get_topic_presets()}


@app.get(
    "/metadata/topics/{key}",
    tags=["metadata"],
    response_model=TopicMetadataResponse,
)
async def metadata_topic_by_key(key: TopicEnum) -> Any:
    """Get topic by key."""
    return {"result": {key.value: get_topic_preset(key.value)}}


@app.get(
    "/metadata/attributes",
    tags=["metadata"],
    response_model=AttributeMetadataResponse,
)
async def metadata_attribute() -> Any:
    """Get all attributes."""
    return {"result": load_attributes()}


@app.get(
    "/metadata/quality-dimensions",
    tags=["metadata"],
)
async def metadata_quality_dimensions() -> QualityDimensionMetadataResponse:
    """Get quality dimensions."""
    return QualityDimensionMetadataResponse(result=get_quality_dimensions())


@app.get("/metadata/quality-dimensions/{key}", tags=["metadata"])
async def metadata_quality_dimension_by_key(
    key: QualityDimensionEnum,
) -> QualityDimensionMetadataResponse:
    """Get quality dimension by key."""
    return QualityDimensionMetadataResponse(
        result={key.value: get_quality_dimension(key.value)}
    )


@app.get(
    "/metadata/indicators",
    tags=["metadata"],
    response_model=IndicatorMetadataResponse,
)
async def metadata_indicators() -> Any:
    """Get metadata of all indicators."""
    return {"result": get_indicator_metadata()}


@app.get(
    "/metadata/indicators/{key}",
    tags=["metadata"],
    response_model=IndicatorMetadataResponse,
)
async def metadata_indicators_by_key(key: IndicatorEnum) -> Any:
    """Get metadata of an indicator by key."""
    metadata = get_indicator(key.value)
    return {"result": {key.value: metadata}}


@app.get(
    "/metadata/indicators/{key}/coverage",
    tags=["metadata"],
    response_model=IndicatorMetadataCoverageResponse,
)
async def metadata_indicators_coverage(
    key: IndicatorEnum,
    inverse: bool = False,
) -> Any:
    """Get coverage geometry of an indicator by key."""
    return await get_coverage(key.value, inverse)
