from contextvars import ContextVar

import pytest
from pydantic import ValidationError

from ohsome_quality_api.api.request_context import RequestContext
from ohsome_quality_api.api.request_models import (
    AttributeCompletenessFilterRequest,
    AttributeCompletenessKeyRequest,
    BaseBpolys,
    BridgesThematicAccuracyRequest,
    IndicatorRequest,
    LandCoverCompletenessRequest,
    LandCoverThematicAccuracyRequest,
    RoadsThematicAccuracyRequest,
)


@pytest.fixture
def mock_request_context_mapping_saturation(monkeypatch):
    """Mock request context for /indicators/mapping-saturation."""
    request_context: ContextVar[RequestContext] = ContextVar("request_context")
    request_context.set(RequestContext(path_parameters={"key": "mapping-saturation"}))
    monkeypatch.setattr(
        "ohsome_quality_api.api.request_models.request_context", request_context
    )


def test_bpolys_valid(
    feature_collection_germany_heidelberg,
    feature_collection_heidelberg_bahnstadt_bergheim_weststadt,
):
    # Single Feature
    BaseBpolys(bpolys=feature_collection_germany_heidelberg)
    # Multiple Features
    BaseBpolys(bpolys=feature_collection_heidelberg_bahnstadt_bergheim_weststadt)


def test_bpolys_invalid(feature_collection_invalid):
    with pytest.raises(ValidationError):
        BaseBpolys(bpolys=feature_collection_invalid)


def test_bpolys_unsupported_object_type_feature(feature_germany_heidelberg):
    with pytest.raises(ValidationError):
        BaseBpolys(bpolys=feature_germany_heidelberg)


def test_bpolys_unsupported_object_type(geojson_unsupported_object_type):
    with pytest.raises(ValidationError):
        BaseBpolys(bpolys=geojson_unsupported_object_type)


def test_bpolys_unsupported_geometry_type(feature_collection_unsupported_geometry_type):
    with pytest.raises(ValidationError):
        BaseBpolys(bpolys=feature_collection_unsupported_geometry_type)


@pytest.mark.usefixtures("mock_request_context_mapping_saturation")
def test_indicator_request_mapping_saturation(bpolys, topic_key_buildings):
    IndicatorRequest(bpolys=bpolys, topic=topic_key_buildings)


@pytest.mark.usefixtures("mock_request_context_mapping_saturation")
def test_indicator_request_invalid_indicator_topic_combination(
    bpolys, topic_key_buildings
):
    with pytest.raises(ValidationError):
        IndicatorRequest(bpolys=bpolys, topic="foo")


@pytest.mark.usefixtures("mock_request_context_mapping_saturation")
def test_indicator_request_include_figure(bpolys, topic_key_buildings):
    IndicatorRequest(bpolys=bpolys, topic=topic_key_buildings, include_figure=False)


@pytest.mark.usefixtures("mock_request_context_mapping_saturation")
def test_indicator_request_clipped(bpolys, topic_key_buildings):
    request = IndicatorRequest(bpolys=bpolys, topic=topic_key_buildings, clipped=True)
    assert request.clipped is True


def test_indicator_request_invalid_topic(bpolys):
    with pytest.raises(ValidationError):
        IndicatorRequest(bpolys=bpolys, topic="foo")


def test_attribute_completeness_missing_attribute(bpolys, topic_key_buildings):
    with pytest.raises(ValidationError):
        AttributeCompletenessKeyRequest(bpolys=bpolys, topic=topic_key_buildings)


def test_attribute_completeness_invalid_attribute(bpolys, topic_key_buildings):
    with pytest.raises(ValidationError):
        AttributeCompletenessKeyRequest(
            bpolys=bpolys,
            topic=topic_key_buildings,
            attributes="roads",
        )


def test_attribute_completeness_indicator_request_invalid_indicator_topic_combination(
    bpolys,
    attribute_key_height,
):
    with pytest.raises(ValidationError):
        AttributeCompletenessKeyRequest(
            bpolys=bpolys,
            topic="foo",
            attributes=attribute_key_height,
        )


def test_attribute_completeness(bpolys, topic_key_buildings):
    with pytest.raises(ValueError):
        AttributeCompletenessKeyRequest(
            bpolys=bpolys,
            topic=topic_key_buildings,
            attributes="foo",
        )


def test_attribute_completeness_single_attribute(
    bpolys,
    topic_key_buildings,
    attribute_key_height,
):
    AttributeCompletenessKeyRequest(
        bpolys=bpolys,
        topic=topic_key_buildings,
        attributes=attribute_key_height,
    )


def test_attribute_completeness_multiple_attributes(
    bpolys,
    topic_key_buildings,
    attribute_key_multiple,
):
    AttributeCompletenessKeyRequest(
        bpolys=bpolys,
        topic=topic_key_buildings,
        attributes=attribute_key_multiple,
    )


def test_attribute_completeness_attribute_filter(
    bpolys,
    topic_key_buildings,
    attribute_filter,
    attribute_title,
):
    AttributeCompletenessFilterRequest(
        bpolys=bpolys,
        topic=topic_key_buildings,
        attribute_filter=attribute_filter,
        attribute_title=attribute_title,
    )


def test_land_cover_thematic_accuracy_request(bpolys):
    # corine class parameter is optional (default all corine classes)
    LandCoverThematicAccuracyRequest(bpolys=bpolys, topic="land-cover")


def test_land_cover_thematic_accuracy_request_invalid_topic(bpolys):
    with pytest.raises(ValidationError):
        LandCoverThematicAccuracyRequest(bpolys=bpolys, topic="buildings")


def test_land_cover_thematic_accuracy_request_corine_class(bpolys):
    # Corine class 23 represents Pastures
    LandCoverThematicAccuracyRequest(
        bpolys=bpolys, topic="land-cover", corine_land_cover_class="23"
    )
    with pytest.raises(Exception):  # noqa
        # Corine class 1 is invalid
        LandCoverThematicAccuracyRequest(
            bpolys=bpolys, topic="land-cover", corine_land_cover_class="1"
        )


def test_land_cover_completeness_request(bpolys):
    LandCoverCompletenessRequest(bpolys=bpolys, topic="land-cover")


def test_land_cover_completeness_request_invalid_topic(bpolys):
    with pytest.raises(ValidationError):
        LandCoverCompletenessRequest(bpolys=bpolys, topic="building-count")


def test_roads_thematic_accuracy_request_all_attributes(bpolys):
    # attribute parameter is optional (default all attributes)
    RoadsThematicAccuracyRequest(bpolys=bpolys, topic="roads")


def test_roads_thematic_accuracy_request_specific_attribute(bpolys):
    RoadsThematicAccuracyRequest(bpolys=bpolys, topic="roads", attribute="surface")


def test_roads_thematic_accuracy_request_specific_attribute_invalid(bpolys):
    with pytest.raises(ValueError):
        RoadsThematicAccuracyRequest(bpolys=bpolys, topic="roads", attribute="foo")


def test_roads_thematic_accuracy_request_invalid_topic(bpolys):
    with pytest.raises(ValueError):
        RoadsThematicAccuracyRequest(
            bpolys=bpolys,
            topic="buildings",
            attribute="surface",
        )


def test_bridges_thematic_accuracy_request_all_attributes(bpolys):
    # attribute parameter is optional (default all attributes)
    BridgesThematicAccuracyRequest(bpolys=bpolys, topic="bridges_all_ways")


def test_bridges_thematic_accuracy_request_specific_attribute(bpolys):
    BridgesThematicAccuracyRequest(
        bpolys=bpolys, topic="bridges_all_ways", attribute="width"
    )


def test_bridges_thematic_accuracy_request_specific_attribute_invalid(bpolys):
    with pytest.raises(ValueError):
        BridgesThematicAccuracyRequest(
            bpolys=bpolys, topic="bridges_all_ways", attribute="foo"
        )


def test_bridges_thematic_accuracy_request_invalid_topic(bpolys):
    with pytest.raises(ValueError):
        BridgesThematicAccuracyRequest(
            bpolys=bpolys,
            topic="buildings",
            attribute="width",
        )
