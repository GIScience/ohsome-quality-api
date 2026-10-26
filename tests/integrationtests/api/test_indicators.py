"""Tests for computing indicators.

Validate the response from requests to the `/indicators` endpoint of the API.
"""

import asyncpg_recorder
import pytest
from pytest_approval.main import verify
from schema import Optional, Or, Schema

from tests.integrationtests.utils import oqapi_vcr

ENDPOINT = "/indicators/"


RESPONSE_SCHEMA_JSON = Schema(
    schema={
        "apiVersion": str,
        "attribution": {
            "url": str,
            Optional("text"): str,
        },
        "result": [
            {
                Optional("id"): Or(str, int),
                "metadata": {
                    "name": str,
                    "description": str,
                },
                "topic": {
                    "name": str,
                    "description": str,
                },
                "result": {
                    "timestamp": str,
                    "timestampOSM": str,
                    "value": Or(float, str, int, None),
                    "label": str,
                    "description": str,
                    Optional("figure"): dict,
                },
            }
        ],
    },
    name="json",
    ignore_extra_keys=True,
)


RESPONSE_SCHEMA_GEOJSON = Schema(
    schema={
        "apiVersion": str,
        "attribution": {
            "url": str,
            Optional("text"): str,
        },
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": dict,
                Optional("id"): Or(str, int),
                "properties": {
                    "metadata": {
                        "name": str,
                        "description": str,
                    },
                    "topic": {
                        "name": str,
                        "description": str,
                    },
                    "result": {
                        "timestamp": str,
                        "timestampOSM": Or(str),
                        "value": Or(float, str, int, None),
                        "label": str,
                        "description": str,
                        "figure": dict,
                    },
                },
            }
        ],
    },
    name="geojson",
    ignore_extra_keys=True,
)

# global param for all tests of this module
pytestmark = pytest.mark.parametrize(
    "headers,schema",
    [
        ({"accept": "*/*"}, RESPONSE_SCHEMA_JSON),
        ({"accept": "application/json"}, RESPONSE_SCHEMA_JSON),
        ({"accept": "application/geo+json"}, RESPONSE_SCHEMA_GEOJSON),
    ],
)


@oqapi_vcr.use_cassette
@pytest.mark.parametrize(
    "indicator,topic",
    [
        ("mapping-saturation", "buildings"),
        ("currentness", "buildings"),
    ],
)
def test_indicators(
    client,
    bpolys,
    headers,
    schema,
    indicator,
    topic,
):
    """Minimal viable request for a single bpoly."""
    endpoint = ENDPOINT + indicator
    parameters = {
        "bpolys": bpolys,
        "topic": topic,
    }
    response = client.post(endpoint, json=parameters, headers=headers)
    assert schema.is_valid(response.json())


@oqapi_vcr.use_cassette
@pytest.mark.parametrize("indicator", ("mapping-saturation", "currentness"))
def test_indicators_custom_topic(
    client,
    bpolys,
    headers,
    schema,
    indicator,
):
    """Minimal viable request for a single bpoly."""
    endpoint = ENDPOINT + indicator
    ohsome_filter = "spring=yes and geometry:point"
    parameters = {
        "bpolys": bpolys,
        "topic": "custom-topic",
        "topicFilter": ohsome_filter,
        "topicTitle": "Custom Topic",
        "measure": "count",
    }
    response = client.post(endpoint, json=parameters, headers=headers)
    result = response.json()
    assert schema.is_valid(result)
    if headers["accept"] == "application/geo+json":
        assert result["features"][0]["properties"]["topic"]["filter"] == ohsome_filter
    else:
        assert result["result"][0]["topic"]["filter"] == ohsome_filter


@oqapi_vcr.use_cassette
def test_indicators_attribute_completeness(
    client,
    bpolys,
    headers,
    schema,
):
    endpoint = ENDPOINT + "attribute-completeness"
    parameters = {"bpolys": bpolys, "topic": "buildings", "attributes": ["height"]}
    response = client.post(endpoint, json=parameters, headers=headers)
    assert schema.is_valid(response.json())


@oqapi_vcr.use_cassette
def test_indicators_attribute_completeness_custom_attribute(
    client,
    bpolys,
    headers,
    schema,
):
    endpoint = ENDPOINT + "attribute-completeness"
    ohsome_filter = "height=*"
    parameters = {
        "bpolys": bpolys,
        "topic": "buildings",
        "attributeFilter": ohsome_filter,
        "attributeTitle": "height",
    }
    response = client.post(endpoint, json=parameters, headers=headers)
    assert schema.is_valid(response.json())


@pytest.mark.usefixtures("schema")
def test_indicators_attribute_completeness_without_attribute(
    client,
    bpolys,
    headers,
):
    endpoint = ENDPOINT + "attribute-completeness"
    parameters = {
        "bpolys": bpolys,
        "topic": "buildings",
    }
    response = client.post(endpoint, json=parameters, headers=headers)
    assert response.status_code == 422
    content = response.json()
    assert content["type"] == "RequestValidationError"


@pytest.mark.usefixtures("schema")
def test_indicators_attribute_completeness_with_invalid_attribute_for_topic(
    client,
    bpolys,
    headers,
):
    endpoint = ENDPOINT + "attribute-completeness"
    parameters = {
        "bpolys": bpolys,
        "topic": "buildings",
        # the following attribute is not valid for topic 'buildings'
        "attributes": ["maxspeed"],
    }
    response = client.post(endpoint, json=parameters, headers=headers)
    assert response.status_code == 422
    content = response.json()
    assert content["type"] == "RequestValidationError"
    assert verify(content["detail"][0]["msg"])


@oqapi_vcr.use_cassette
def test_indicators_attribute_completeness_with_custom_topic(
    client,
    bpolys,
    headers,
    schema,
):
    endpoint = ENDPOINT + "attribute-completeness"
    parameters = {
        "bpolys": bpolys,
        "topic": "custom-topic",
        "topicFilter": "spring=yes and geometry:point",
        "topicTitle": "",
        "measure": "count",
        "attributes": ["height"],
    }
    response = client.post(endpoint, json=parameters, headers=headers)
    assert response.status_code == 422
    content = response.json()
    assert content["type"] == "RequestValidationError"
    assert verify(content["detail"][0]["msg"])


@oqapi_vcr.use_cassette
def test_indicators_attribute_completeness_with_custom_topic_and_custom_attribute(
    client,
    bpolys,
    headers,
    schema,
):
    endpoint = ENDPOINT + "attribute-completeness"
    parameters = {
        "bpolys": bpolys,
        "topic": "custom-topic",
        "topicFilter": "spring=yes and geometry:point",
        "topicTitle": "Spring",
        "measure": "count",
        "attributeFilter": "man_made=spring_box",
        "attributeTitle": "Spring Box",
    }
    response = client.post(endpoint, json=parameters, headers=headers)
    assert schema.is_valid(response.json())


@oqapi_vcr.use_cassette
def test_mapping_saturation_fc(
    client,
    feature_collection_heidelberg_bahnstadt_bergheim_weststadt,
    headers,
    schema,
):
    """Minimal viable request for multiple bpolys."""
    endpoint = ENDPOINT + "mapping-saturation"
    parameters = {
        "bpolys": feature_collection_heidelberg_bahnstadt_bergheim_weststadt,
        "topic": "buildings",
    }
    response = client.post(endpoint, json=parameters, headers=headers)
    assert schema.is_valid(response.json())


@oqapi_vcr.use_cassette
def test_mapping_saturation_include_figure_true(client, bpolys, headers, schema):
    endpoint = ENDPOINT + "mapping-saturation"
    parameters = {"bpolys": bpolys, "topic": "buildings", "includeFigure": True}
    response = client.post(endpoint, json=parameters, headers=headers)
    content = response.json()
    if schema == RESPONSE_SCHEMA_JSON:
        assert content["result"][0]["result"]["figure"] is not None
    elif schema == RESPONSE_SCHEMA_GEOJSON:
        assert content["features"][0]["properties"]["result"]["figure"] is not None
    else:
        raise AssertionError()


@oqapi_vcr.use_cassette
def test_mapping_saturation_include_figure_false(client, bpolys, headers, schema):
    endpoint = ENDPOINT + "mapping-saturation"
    parameters = {"bpolys": bpolys, "topic": "buildings", "includeFigure": False}
    response = client.post(endpoint, json=parameters, headers=headers)
    content = response.json()
    if schema == RESPONSE_SCHEMA_JSON:
        assert content["result"][0]["result"]["figure"] is None
    elif schema == RESPONSE_SCHEMA_GEOJSON:
        assert content["features"][0]["properties"]["result"]["figure"] is None
    else:
        raise AssertionError()


def test_mapping_saturation_additional_parameter_foo(client, bpolys, headers, schema):
    endpoint = ENDPOINT + "mapping-saturation"
    parameters = {"bpolys": bpolys, "topic": "buildings", "attribute": "foo"}
    response = client.post(endpoint, json=parameters, headers=headers)
    assert response.status_code == 422
    content = response.json()
    assert content["type"] == "RequestValidationError"


def test_mapping_saturation_additional_parameter_attribute(
    client, bpolys, headers, schema
):
    endpoint = ENDPOINT + "mapping-saturation"
    parameters = {"bpolys": bpolys, "topic": "buildings", "attribute": "height"}
    response = client.post(endpoint, json=parameters, headers=headers)
    assert response.status_code == 422
    content = response.json()
    assert content["type"] == "RequestValidationError"


def test_mapping_saturation_custom_topic_missing_filter(
    client, bpolys, headers, schema
):
    endpoint = ENDPOINT + "mapping-saturation"
    parameters = {"bpolys": bpolys, "topic": "custom-topic"}  # missing topic_filter
    response = client.post(endpoint, json=parameters, headers=headers)
    assert response.status_code == 422
    content = response.json()
    assert content["type"] == "RequestValidationError"


def test_mapping_saturation_custom_topic_key_with_filter(
    client, bpolys, headers, schema
):
    endpoint = ENDPOINT + "mapping-saturation"
    parameters = {
        "bpolys": bpolys,
        "topic": "buildings",
        "topicFilter": "spring=yes and geometry:point",  # invalid with topic
        "topicTitle": "Spring",  # invalid with topic
        "measure": "count",  # invalid with topic
    }
    response = client.post(endpoint, json=parameters, headers=headers)
    assert response.status_code == 422
    content = response.json()
    assert content["type"] == "RequestValidationError"


@asyncpg_recorder.use_cassette
@pytest.mark.asyncio
async def test_indicators_roads_thematic_accuracy_specific_attribute(
    client,
    bpolys,
    headers,
    schema,
):
    endpoint = ENDPOINT + "roads-thematic-accuracy"
    parameters = {
        "bpolys": bpolys,
        "topic": "roads",
        "attribute": "surface",
    }
    response = client.post(endpoint, json=parameters, headers=headers)
    assert schema.is_valid(response.json())


@asyncpg_recorder.use_cassette
@pytest.mark.asyncio
async def test_indicators_roads_thematic_accuracy_all_attributes(
    client,
    bpolys,
    headers,
    schema,
):
    endpoint = ENDPOINT + "roads-thematic-accuracy"
    parameters = {"bpolys": bpolys, "topic": "roads"}
    response = client.post(endpoint, json=parameters, headers=headers)
    assert schema.is_valid(response.json())


@asyncpg_recorder.use_cassette
@pytest.mark.asyncio
async def test_indicators_roads_thematic_accuracy_invalid_attribute(
    client,
    bpolys,
    headers,
    schema,
):
    endpoint = ENDPOINT + "roads-thematic-accuracy"
    parameters = {"bpolys": bpolys, "topic": "roads", "attribute": "foo"}
    response = client.post(endpoint, json=parameters, headers=headers)
    assert response.status_code == 422


@asyncpg_recorder.use_cassette
@pytest.mark.asyncio
async def test_indicators_roads_thematic_accuracy_invalid_topic(
    client,
    bpolys,
    headers,
    schema,
):
    endpoint = ENDPOINT + "roads-thematic-accuracy"
    parameters = {"bpolys": bpolys, "topic": "buildings"}
    response = client.post(endpoint, json=parameters, headers=headers)
    assert response.status_code == 422


@asyncpg_recorder.use_cassette
@pytest.mark.asyncio
async def test_indicators_bridges_thematic_accuracy_specific_attribute(
    client,
    bpolys,
    headers,
    schema,
):
    endpoint = ENDPOINT + "bridges-thematic-accuracy"
    parameters = {
        "bpolys": bpolys,
        "topic": "bridges_all_ways",
        "attribute": "width",
    }
    response = client.post(endpoint, json=parameters, headers=headers)
    assert schema.is_valid(response.json())


@asyncpg_recorder.use_cassette
@pytest.mark.asyncio
async def test_indicators_bridges_thematic_accuracy_all_attributes(
    client,
    bpolys,
    headers,
    schema,
):
    endpoint = ENDPOINT + "bridges-thematic-accuracy"
    parameters = {"bpolys": bpolys, "topic": "bridges_all_ways"}
    response = client.post(endpoint, json=parameters, headers=headers)
    assert schema.is_valid(response.json())


@asyncpg_recorder.use_cassette
@pytest.mark.asyncio
async def test_indicators_bridges_thematic_accuracy_invalid_attribute(
    client,
    bpolys,
    headers,
    schema,
):
    endpoint = ENDPOINT + "bridges-thematic-accuracy"
    parameters = {"bpolys": bpolys, "topic": "bridges_all_ways", "attribute": "foo"}
    response = client.post(endpoint, json=parameters, headers=headers)
    assert response.status_code == 422


@asyncpg_recorder.use_cassette
@pytest.mark.asyncio
async def test_indicators_bridges_thematic_accuracy_invalid_topic(
    client,
    bpolys,
    headers,
    schema,
):
    endpoint = ENDPOINT + "bridges-thematic-accuracy"
    parameters = {"bpolys": bpolys, "topic": "buildings"}
    response = client.post(endpoint, json=parameters, headers=headers)
    assert response.status_code == 422
