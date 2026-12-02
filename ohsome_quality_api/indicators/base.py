import json
import os
from abc import ABCMeta, abstractmethod

import plotly.graph_objects as go
import yaml
from fastapi_i18n import _
from geojson import Feature, Polygon

from ohsome_quality_api.definitions import get_attribution
from ohsome_quality_api.indicators.definitions import get_indicator
from ohsome_quality_api.indicators.models import (
    IndicatorMetadata,
    IndicatorTemplates,
    Result,
)
from ohsome_quality_api.topics.models import Topic
from ohsome_quality_api.utils.helper import (
    camel_to_hyphen,
    camel_to_snake,
    get_module_dir,
    json_serialize,
)


class BaseIndicator(metaclass=ABCMeta):
    """The base class of every indicator."""

    def __init__(
        self,
        topic: Topic,
        feature: Feature,
    ) -> None:
        self.metadata: IndicatorMetadata = get_indicator(
            camel_to_hyphen(type(self).__name__)
        )
        self.templates: IndicatorTemplates = self.get_template()
        self.topic: Topic = topic
        self.feature: Feature = feature
        self.result: Result = Result(
            description=self.templates.label_description.undefined
        )
        self._get_default_figure()

    @property
    def data(self) -> dict | None:
        return None

    def as_dict(self, exclude_label: bool = False) -> dict:
        if exclude_label:
            result = self.result.model_dump(by_alias=True, exclude={"label"})
        else:
            result = self.result.model_dump(by_alias=True)
        raw_dict = {
            "metadata": self.metadata.model_dump(by_alias=True),
            "topic": self.topic.model_dump(
                by_alias=True,
                exclude={"ratio_filter"},
            ),
            "result": result,
            **self.feature.properties,
        }
        if self.data is not None:
            raw_dict["data"] = json.loads(
                json.dumps(self.data, default=json_serialize).encode()
            )
        if "id" in self.feature:
            raw_dict["id"] = self.feature.id
        return raw_dict

    def as_feature(self, exclude_label=False) -> Feature:
        """Return a GeoJSON Feature object.

        The properties of the Feature contains the attributes of the indicator.
        The geometry (and properties) of the input GeoJSON object is preserved.
        """
        properties = self.as_dict(exclude_label)
        if "id" in self.feature:
            return Feature(
                id=self.feature.id,
                geometry=self.feature.geometry,
                properties=properties,
            )
        else:
            return Feature(
                geometry=self.feature.geometry,
                properties=properties,
            )

    @classmethod
    def attribution(cls) -> str:
        """Return data attribution as text.

        Defaults to OpenStreetMap attribution.

        This property should be overwritten by the Sub Class if additional data
        attribution is necessary.
        """
        return get_attribution(["OSM"])

    @classmethod
    async def coverage(cls, inverse=False) -> list[Feature]:
        """Return coverage geometries. Default is global coverage."""
        if inverse is False:
            return [
                Feature(
                    geometry=Polygon(
                        coordinates=[
                            [
                                (-180, 90),
                                (-180, -90),
                                (180, -90),
                                (180, 90),
                                (-180, 90),
                            ]
                        ]
                    )
                )
            ]
        else:
            return [Feature(geometry=Polygon(coordinates=[]))]

    @abstractmethod
    async def preprocess(self) -> None:
        """Get fetch and preprocess data.

        Fetch data from the ohsome API and/or from the geodatabase asynchronously.
        Preprocess data for calculation and save those as attributes.
        """
        pass

    @abstractmethod
    def calculate(self) -> None:
        """Calculate indicator results.

        Writes the results to the result attribute.
        """
        pass

    def create_figure(self) -> None:
        self._build_figure()
        self._brand_figure()

    @abstractmethod
    def _build_figure(self) -> None:
        """Build the result figure. Implemented by each indicator."""
        pass

    def _brand_figure(self) -> None:
        """Add a small "Powered by HeiGIT" caption to the result figure."""
        if self.result.figure is None:
            return
        layout = self.result.figure["layout"]
        # pull tick labels away from the axis line (leaving tick marks
        # themselves unchanged) so the caption fits between the axis and
        # its labels instead of over them
        for key, axis in layout.items():
            if (
                key.startswith("xaxis")
                and isinstance(axis, dict)
                and axis.get("visible", True)
            ):
                axis["ticks"] = "outside"
                axis["ticklabelstandoff"] = max(axis.get("ticklabelstandoff") or 0, 10)
        layout.setdefault("annotations", []).append(self._watermark_annotation())

    def _watermark_annotation(self) -> dict:
        """Return the "Powered by HeiGIT" annotation.

        Overwrite in a subclass to place the watermark elsewhere on the
        figure if the default bottom-right corner collides with the
        indicator's own figure elements.
        """
        return {
            "text": "Powered by HeiGIT",
            "xref": "paper",
            "yref": "paper",
            "x": 1,
            "y": 0,
            "xanchor": "right",
            "yanchor": "top",
            "showarrow": False,
            "font": {"size": 10, "color": "rgba(0,0,0,0.45)"},
        }

    def _get_default_figure(self) -> None:
        fig = go.Figure(
            go.Pie(
                values=[1],
                labels=[_("The creation of the Indicator was unsuccessful.")],
                texttemplate="%{label}",
                textposition="inside",
            ),
        )
        fig.update_traces(
            marker=dict(colors=["rgba(0, 0, 0, 0)"]),
            hoverinfo="none",
        )
        fig.update_layout(
            title_text=self.metadata.name,
            plot_bgcolor="white",
            paper_bgcolor="white",
            showlegend=False,
        )

        raw = fig.to_dict()
        raw["layout"].pop("template")  # remove boilerplate
        self.result.figure = raw

    def get_template(self) -> IndicatorTemplates:
        """Get template for indicator."""
        indicator_key = camel_to_snake(type(self).__name__)
        directory = get_module_dir(f"ohsome_quality_api.indicators.{indicator_key}")
        file = os.path.join(directory, "templates.yaml")
        with open(file, "r") as file:
            raw = yaml.safe_load(file)
        templates = IndicatorTemplates(**raw)
        return templates
