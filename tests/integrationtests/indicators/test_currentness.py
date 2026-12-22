import json
import os
from datetime import datetime
from unittest.mock import patch

import geojson
import pytest
from pydantic_core import to_jsonable_python
from pytest_approval.main import verify, verify_plotly

from ohsome_quality_api.definitions import Color
from ohsome_quality_api.indicators import Currentness
from ohsome_quality_api.indicators.currentness.indicator import (
    Bin,
    check_major_edge_cases,
    check_minor_edge_cases,
    create_bin,
    get_median_month,
    get_num_months_last_contrib,
    month_to_year_month,
)
from ohsome_quality_api.topics.definitions import get_topic_preset
from tests.integrationtests.utils import get_topic_fixture, oqapi_vcr


class TestInit:
    def test_thresholds_default(self, topic_buildings, feature_germany_heidelberg):
        """Test topic specific thresholds setting after init of indicator."""
        indicator = Currentness(topic_buildings, feature_germany_heidelberg)
        assert indicator.up_to_date == 36
        assert indicator.out_of_date == 96
        assert indicator.th_source == ""

    def test_thresholds_topic(self, feature_germany_heidelberg):
        """Test default thresholds setting after init of indicator."""
        indicator = Currentness(
            feature=feature_germany_heidelberg,
            topic=get_topic_fixture("roads"),
        )
        assert indicator.up_to_date == 48
        assert indicator.out_of_date == 96
        assert (
            indicator.th_source
            == "https://wiki.openstreetmap.org/wiki/StreetComplete/Quests"
        )


@pytest.mark.asyncio
class TestPreprocess:
    @oqapi_vcr.use_cassette
    async def test_preprocess(
        self,
        topic_buildings,
        feature_germany_heidelberg,
    ):
        indicator = Currentness(topic_buildings, feature_germany_heidelberg)
        await indicator.preprocess()
        assert len(indicator.bin_total.contrib_abs) > 0
        assert indicator.contrib_sum > 0
        assert isinstance(indicator.result.timestamp, datetime)
        assert isinstance(indicator.result.timestamp_osm, datetime)

    @oqapi_vcr.use_cassette
    async def test_preprocess_clipped(
        self,
        topic_buildings,
        feature_germany_heidelberg,
    ):
        indicator = Currentness(
            topic_buildings, feature_germany_heidelberg, clipped=True
        )
        await indicator.preprocess()
        assert indicator.clipped is True
        assert len(indicator.bin_total.contrib_abs) > 0
        assert indicator.contrib_sum > 0
        assert isinstance(indicator.result.timestamp, datetime)
        assert isinstance(indicator.result.timestamp_osm, datetime)

    @pytest.mark.parametrize(
        "topic_key",
        # three different aggregation types: count, area and length
        ["buildings", "forests", "roads"],
    )
    @oqapi_vcr.use_cassette
    async def test_preprocess_aggregation_types(
        self,
        topic_key,
        feature_germany_heidelberg,
    ):
        topic = get_topic_preset(topic_key)
        indicator = Currentness(topic, feature_germany_heidelberg)
        await indicator.preprocess()
        assert len(indicator.bin_total.contrib_abs) > 0
        assert indicator.contrib_sum > 0
        assert isinstance(indicator.result.timestamp, datetime)
        assert isinstance(indicator.result.timestamp_osm, datetime)


@pytest.mark.asyncio
class TestCalculation:
    @oqapi_vcr.use_cassette
    async def test_calculate(self, topic_buildings, feature_germany_heidelberg):
        indicator = Currentness(topic_buildings, feature_germany_heidelberg)
        await indicator.preprocess()
        indicator.calculate()
        assert indicator.result.value >= 0.0
        assert indicator.result.label == "green"
        assert len(indicator.bin_up_to_date.timestamps) == indicator.up_to_date
        assert verify(indicator.result.description)

    @oqapi_vcr.use_cassette
    async def test_months_without_edit(
        self,
        topic_buildings,
        feature_germany_heidelberg,
    ):
        indicator = Currentness(topic_buildings, feature_germany_heidelberg)
        await indicator.preprocess()
        indicator.contrib_sum = 30
        indicator.bin_total.contrib_abs = [
            0 if i < 13 else c for i, c in enumerate(indicator.bin_total.contrib_abs)
        ]
        indicator.calculate()
        assert verify(indicator.result.description)

    @oqapi_vcr.use_cassette
    async def test_no_subway_stations(self):
        """Test area with no subway stations"""
        infile = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "../fixtures",
            "niger-kanan-bakache.geojson",
        )
        with open(infile, "r") as f:
            feature = geojson.load(f)

        indicator = Currentness(
            feature=feature, topic=get_topic_fixture("subway-stations")
        )
        await indicator.preprocess()
        assert indicator.contrib_sum == 0

        indicator.calculate()
        assert indicator.result.label == "undefined"
        assert indicator.result.value is None
        assert verify(indicator.result.description)
        indicator.create_figure()
        assert isinstance(indicator.result.figure, dict)
        assert verify_plotly(indicator.result.figure)

    @pytest.mark.parametrize(
        "topic_key",
        # three different aggregation types: count, area and length
        ["buildings", "forests", "roads"],
    )
    @oqapi_vcr.use_cassette
    async def test_calculate_aggregation_types_low_contributions(
        self,
        topic_key,
        feature_germany_heidelberg,
    ):
        topic = get_topic_preset(topic_key)
        indicator = Currentness(topic, feature_germany_heidelberg)
        await indicator.preprocess()
        if topic_key == "buildings":
            indicator.contrib_sum = 1
        else:
            indicator.contrib_sum = 0.5
        indicator.calculate()
        assert verify(indicator.result.description)

    @pytest.mark.parametrize(
        "topic_key",
        # three different aggregation types: count, area and length
        ["buildings", "forests", "roads"],
    )
    @oqapi_vcr.use_cassette
    async def test_calculate_aggregation_types(
        self,
        topic_key,
        feature_germany_heidelberg,
    ):
        topic = get_topic_preset(topic_key)
        indicator = Currentness(topic, feature_germany_heidelberg)
        await indicator.preprocess()
        indicator.calculate()
        assert verify(indicator.result.description)


@pytest.mark.asyncio(loop_scope="class")
class TestFigure:
    @oqapi_vcr.use_cassette
    async def test_create_figure(
        self,
        topic_buildings,
        feature_germany_heidelberg,
    ):
        indicator = Currentness(topic_buildings, feature_germany_heidelberg)
        await indicator.preprocess()
        indicator.calculate()
        indicator.create_figure()
        assert isinstance(indicator.result.figure, dict)
        assert verify_plotly(indicator.result.figure)

    @oqapi_vcr.use_cassette
    async def test_outdated_features_plotting(
        self,
        topic_buildings,
        feature_germany_heidelberg,
    ):
        """Create a figure with features in the out-of-date category only"""
        i = Currentness(topic_buildings, feature_germany_heidelberg)
        await i.preprocess()
        len_contribs = len(i.bin_total.contrib_abs) - 84
        i.bin_total.contrib_abs[:len_contribs] = [0] * len_contribs
        new_total = sum(i.bin_total.contrib_abs)
        i.bin_total.contrib_rel = [
            value / new_total for value in i.bin_total.contrib_abs
        ]
        i.calculate()
        i.create_figure()
        assert verify(json.dumps(to_jsonable_python(i.result.figure)))

    @oqapi_vcr.use_cassette
    async def test_get_source(self, topic_buildings, feature_germany_heidelberg):
        indicator = Currentness(topic_buildings, feature_germany_heidelberg)
        await indicator.preprocess()
        indicator.th_source = ""
        assert indicator.get_source_text() == ""
        indicator.th_source = "www.foo.org"
        assert (
            indicator.get_source_text() == "<a href='www.foo.org' target='_blank'>*</a>"
        )

    @oqapi_vcr.use_cassette
    async def test_get_threshold_text(
        self,
        topic_buildings,
        feature_germany_heidelberg,
    ):
        indicator = Currentness(topic_buildings, feature_germany_heidelberg)
        await indicator.preprocess()
        assert indicator.get_threshold_text(Color.RED) == "older than 8 years"
        assert (
            indicator.get_threshold_text(Color.YELLOW) == "between 3 years and 8 years"
        )
        assert indicator.get_threshold_text(Color.GREEN) == "younger than 3 years"


def test_get_last_edited_year():
    given = [3, 0, 5, 0]
    expected = 0
    result = get_num_months_last_contrib(given)
    assert result == expected

    given = [0, 0, 5, 0]
    expected = 2
    result = get_num_months_last_contrib(given)
    assert result == expected


def test_get_median_month():
    given = [0.2, 0, 0.6, 0.2]
    expected = 2
    result = get_median_month(given)
    assert result == expected

    given = [0.6, 0, 0.2, 0.2]
    expected = 0
    result = get_median_month(given)
    assert result == expected


def test_month_to_year_month():
    assert month_to_year_month(1) == "1 month"
    assert month_to_year_month(6) == "6 months"
    assert month_to_year_month(12) == "1 year"
    assert month_to_year_month(13) == "1 year 1 month"
    assert month_to_year_month(14) == "1 year 2 months"
    assert month_to_year_month(100) == "8 years 4 months"


def test_create_bin():
    contrib_abs = [10, 20, 30, 40, 50]
    contrib_rel = [0.1, 0.2, 0.3, 0.4, 0.5]
    timestamps = [
        "2023-01-15",
        "2023-02-15",
        "2023-03-15",
        "2023-04-15",
        "2023-05-15",
    ]

    bin_total = Bin(
        contrib_abs,
        contrib_rel,
        timestamps,
    )

    i = 1  # Start index
    j = 4  # End index

    new_bin = create_bin(bin_total, i, j)

    assert new_bin.contrib_abs == [20, 30, 40]
    assert new_bin.contrib_rel == [0.2, 0.3, 0.4]
    assert new_bin.timestamps == ["2023-02-15", "2023-03-15", "2023-04-15"]

    assert (
        len(new_bin.contrib_abs) == len(new_bin.contrib_rel) == len(new_bin.timestamps)
    )


def test_check_major_edge_cases_no_data():
    result = check_major_edge_cases(0)
    assert "no features of the selected topic" in result


def test_check_major_edge_cases_has_data():
    result = check_major_edge_cases(10)
    assert result == ""


def test_check_minor_edge_cases_low_data(bin_total_factory):
    bin_total = bin_total_factory(contrib_abs=10)
    with patch(
        "ohsome_quality_api.indicators.currentness.indicator.get_num_months_last_contrib",
        return_value=0,
    ):
        result = check_minor_edge_cases(10, bin_total, "count")
    assert "less than 25" in result


def test_check_minor_edge_cases_inactivity(bin_total_factory):
    bin_total = bin_total_factory(contrib_abs=100)
    with patch(
        "ohsome_quality_api.indicators.currentness.indicator.get_num_months_last_contrib",
        return_value=12,
    ):
        result = check_minor_edge_cases(100, bin_total, "count")
    assert "no mapping activity for 12 months" in result


def test_check_minor_edge_cases_area_more_than_25(bin_total_factory):
    bin_total = bin_total_factory(contrib_abs=100)
    with patch(
        "ohsome_quality_api.indicators.currentness.indicator.get_num_months_last_contrib",
        return_value=5,
    ):
        result = check_minor_edge_cases(100, bin_total, "area")
    assert result == ""


def test_check_minor_edge_cases_area_less_than_25(bin_total_factory):
    bin_total = bin_total_factory(contrib_abs=10)
    with patch(
        "ohsome_quality_api.indicators.currentness.indicator.get_num_months_last_contrib",
        return_value=5,
    ):
        result = check_minor_edge_cases(10, bin_total, "area")
    assert result == ""
