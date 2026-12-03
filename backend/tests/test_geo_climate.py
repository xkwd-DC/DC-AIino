"""Foreign climate contracts: geography, missing data, and harvest-year seasons."""
import numpy as np
import pandas as pd
import pytest

from services import geo_climate as geo
from services import panel_cleaner


@pytest.mark.parametrize("axis", [np.array([0., 1., 2.]), np.array([2., 1., 0.])])
def test_grid_lookup_selects_nearest_center(axis):
    values = np.array([0.1, 0.9, 1.1, -1., 3.])
    indices = geo._to_index(axis, values, ascending=axis[0] < axis[-1])
    np.testing.assert_allclose(axis[indices], [0., 1., 1., 0., 2.])


def test_southern_season_uses_previous_october_to_harvest_march():
    current = {v: np.arange(1., 13.) for v in geo.VARS}
    previous = {v: np.arange(101., 113.) for v in geo.VARS}
    result = geo._features(current, -30., previous=previous)
    assert result["gs_ppt"] == pytest.approx(110 + 111 + 112 + 1 + 2 + 3)
    assert result["gs_tmax_mean"] == pytest.approx((110 + 111 + 112 + 1 + 2 + 3) / 6)
    # Changing post-harvest months must not change season features.
    current["ppt"][3:] = 9999
    assert geo._features(current, -30., previous=previous)["gs_ppt"] == result["gs_ppt"]


def test_missing_previous_year_does_not_substitute_current_autumn():
    current = {v: np.ones(12) for v in geo.VARS}
    result = geo._features(current, -30.)
    assert np.isnan(result["gs_ppt"])
    assert result["prec"] == 12


def test_missing_month_does_not_become_zero_rainfall():
    current = {v: np.ones(12) for v in geo.VARS}
    current["ppt"][4] = np.nan
    result = geo._features(current, 30.)
    assert np.isnan(result["gs_ppt"])
    assert np.isnan(result["prec"])


def test_build_preserves_outside_years_and_missing_prior_year(tmp_path, monkeypatch):
    monkeypatch.setattr(geo, "NC_DIR", tmp_path)
    for year in (2012, 2013):
        for var in geo.VARS:
            (tmp_path / f"TerraClimate_{var}_{year}.nc").touch()
    monkeypatch.setattr(geo, "available_years", lambda: [2012, 2013])
    monkeypatch.setattr(geo, "_grid_axes", lambda: (np.array([-30.]), np.array([-50.])))
    calls = []

    def read(var, year, jj, ii):
        calls.append(year)
        return np.full((12, len(jj)), float(year - 2000))

    monkeypatch.setattr(geo, "_read_tiles", read)
    units = [{"index": 0, "lat": -30., "lon": -50.}]
    result = geo.build_climate(units, [2000, 2012, 2013, 2024]).set_index("year")
    assert np.isnan(result.loc[2000, "temp"])
    assert np.isnan(result.loc[2012, "gs_ppt"])
    assert result.loc[2013, "gs_ppt"] == 3 * 12 + 3 * 13
    assert np.isnan(result.loc[2024, "temp"])
    assert set(calls) == {2012, 2013}


def test_empty_geographic_match_preserves_statistics(tmp_path):
    path = tmp_path / "geo.json"
    path.write_text('{"type":"FeatureCollection","features":[{"type":"Feature",'
                    '"properties":{"code":"A","name":"A"},"geometry":{"type":"Polygon",'
                    '"coordinates":[[[0,0],[1,0],[1,1],[0,0]]]}}]}', encoding="utf-8")
    frame = pd.DataFrame({"region_code": ["missing"], "region_name": ["missing"], "year": [2020]})
    result, summary = geo.attach_climate_custom(frame, path)
    assert len(result) == 1 and summary["matched"] == 0 and summary["covered"] == 0
    assert result.loc[0, "match_method"] == "unmatched"


def test_masked_grid_value_stays_missing(monkeypatch):
    class Variable:
        shape = (12, 1, 1)

        def set_auto_mask(self, enabled):
            assert enabled

        def __getitem__(self, key):
            return np.ma.array(np.ones(self.shape), mask=np.ones(self.shape, dtype=bool))

    class Dataset:
        def __getitem__(self, key):
            return Variable()

        def close(self):
            pass

    monkeypatch.setattr(geo, "_open_var", lambda *_: (Dataset(), None))
    result = geo._read_tiles("ppt", 2020, np.array([0]), np.array([0]))
    assert np.isnan(result).all()


def test_custom_report_does_not_deny_observed_2023_truth():
    report = panel_cleaner.build_report([], {"mode": "custom"}, {}, {})
    assert "2023 年无产量真值" not in report
    assert "质心" in report and "跨年" in report


def test_northern_features_keep_april_september_contract():
    current = {v: np.arange(1., 13.) for v in geo.VARS}
    assert geo._features(current, 30.)["gs_ppt"] == sum(range(4, 10))


def test_one_missing_variable_preserves_other_observations(tmp_path, monkeypatch):
    monkeypatch.setattr(geo, "NC_DIR", tmp_path)
    for year in (2012, 2013):
        for var in geo.VARS:
            if not (var == "pet" and year == 2012):
                (tmp_path / f"TerraClimate_{var}_{year}.nc").touch()
    monkeypatch.setattr(geo, "_grid_axes", lambda: (np.array([-30.]), np.array([-50.])))
    monkeypatch.setattr(geo, "_read_tiles", lambda var, year, jj, ii: np.ones((12, len(jj))))
    assert geo.available_years() == [2012, 2013]
    result = geo.build_climate([{"index": 0, "lat": -30., "lon": -50.}], [2013])
    assert result.loc[0, "gs_ppt"] == 6
    assert result.loc[0, "gs_tmax_mean"] == 1
    assert np.isnan(result.loc[0, "gs_pet"])


def test_no_climate_files_preserves_matched_rows(tmp_path, monkeypatch):
    monkeypatch.setattr(geo, "NC_DIR", tmp_path)
    result = geo.build_climate([{"index": 0, "lat": -30., "lon": -50.}], [2000, 2023])
    assert result.year.tolist() == [2000, 2023]
    assert result.gs_ppt.isna().all() and result.temp.isna().all()
