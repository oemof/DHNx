# -*- coding: utf-8 -*-
"""
These tests test little examples for the use of the library.

This file is part of project oemof (). It's copyrighted
by the contributors recorded in the version control history of the file,
available from its original location oemof/oemof/tools/helpers.py

SPDX-License-Identifier: MIT
"""

import copy
import os

import geopandas as gpd
import pandas as pd
from shapely.geometry import LineString

import dhnx

basedir = os.path.dirname(__file__)

dir_import = os.path.join(basedir, "_files/looped_network_import")

thermal_network = dhnx.network.ThermalNetwork(dir_import)


def test_add():
    thermal_network.add("Producer", 5, lat=1, lon=1)

    assert thermal_network.components["producers"].loc[5].to_list() == [
        1.0,
        1.0,
        "Producer",
    ]


def test_remove():
    thermal_network.remove("Consumer", 1)

    assert 4 not in thermal_network.components["consumers"].index


def test_copy_empty_network():
    nw = dhnx.network.ThermalNetwork()
    nw_copy = nw.copy()

    assert nw_copy is not nw
    assert isinstance(nw_copy, dhnx.network.ThermalNetwork)
    assert isinstance(nw_copy.components, dhnx.helpers.Dict)
    assert isinstance(nw_copy.sequences, dhnx.helpers.Dict)
    assert isinstance(nw_copy.results, dhnx.helpers.Dict)
    assert nw_copy.timeindex is None
    assert nw_copy.graph is None
    assert nw_copy.components is not nw.components
    assert nw_copy.components["pipes"] is not nw.components["pipes"]
    assert nw_copy.is_consistent()


def test_copy_deep_independence():
    nw = dhnx.network.ThermalNetwork(dir_import)
    nw.graph = nw.to_nx_graph()
    nw.nx_graph = nw.to_nx_undirected_graph()
    nw.results.optimization = {
        "components": {
            "pipes": pd.DataFrame({"capacity": [10.0, 20.0]}),
        }
    }

    orig_producers_len = len(nw.components["producers"])
    orig_pipe_from = nw.components["pipes"].iloc[0]["from_node"]
    orig_seq_val = nw.sequences["consumers"]["mass_flow"].iloc[0, 0]
    orig_graph_nodes = set(nw.graph.nodes)

    nw_copy = nw.copy()

    assert nw_copy is not nw
    assert nw_copy.is_consistent()
    assert isinstance(nw_copy.components, dhnx.helpers.Dict)
    assert isinstance(nw_copy.sequences, dhnx.helpers.Dict)
    assert isinstance(nw_copy.results, dhnx.helpers.Dict)

    # Mutate components on the copy via add(), remove(), and cell assignment
    nw_copy.add("Producer", 99, lat=1.0, lon=2.0)
    nw_copy.components["pipes"].iloc[0, 0] = "modified-node"
    assert len(nw.components["producers"]) == orig_producers_len
    assert 99 not in nw.components["producers"].index
    assert nw.components["pipes"].iloc[0]["from_node"] == orig_pipe_from

    # Mutate nested sequences DataFrame on the copy
    nw_copy.sequences["consumers"]["mass_flow"].iloc[0, 0] = -999.0
    assert nw.sequences["consumers"]["mass_flow"].iloc[0, 0] == orig_seq_val

    # Mutate nested results DataFrame on the copy
    pipes_res = nw_copy.results.optimization["components"]["pipes"]
    pipes_res.loc[0, "capacity"] = 0.0
    assert (
        nw.results.optimization["components"]["pipes"].loc[0, "capacity"]
        == 10.0
    )

    # Mutate GeoDataFrame component geometry & metadata on the copy
    nw.components["pipes"] = gpd.GeoDataFrame(
        nw.components["pipes"],
        geometry=[
            LineString([(0, 0), (1, i + 1)])
            for i in range(len(nw.components["pipes"]))
        ],
        crs="EPSG:4326",
    )
    nw_geo_copy = nw.copy()
    assert isinstance(nw_geo_copy.components["pipes"], gpd.GeoDataFrame)
    assert nw_geo_copy.components["pipes"].crs == nw.components["pipes"].crs
    nw_geo_copy.components["pipes"].iloc[0, 0] = "geo-changed"
    assert nw.components["pipes"].iloc[0]["from_node"] == orig_pipe_from

    # Mutate component_attrs / available_components on the copy
    nw_copy.available_components.loc["Pipe", "list_name"] = "changed"
    assert nw.available_components.loc["Pipe", "list_name"] == "pipes"
    nw_copy.component_attrs["pipes"]["length"]["type"] = "changed"
    assert nw.component_attrs["pipes"]["length"]["type"] == "float"

    # Mutate timeindex, graph, and dynamic nx_graph on the copy
    assert nw_copy.timeindex is not None
    assert nw_copy.timeindex is not nw.timeindex
    assert nw_copy.timeindex.equals(nw.timeindex)

    assert nw_copy.graph is not nw.graph
    nw_copy.graph.add_node("extra-node", attr={"nested": 1})
    assert set(nw.graph.nodes) == orig_graph_nodes

    assert nw_copy.nx_graph is not nw.nx_graph
    nw_copy.nx_graph.add_node("extra-undirected-node")
    assert "extra-undirected-node" not in nw.nx_graph.nodes


def test_copy_shallow():
    nw = dhnx.network.ThermalNetwork(dir_import)
    nw.graph = nw.to_nx_graph()

    nw_shallow = nw.copy(deep=False)
    nw_stdlib_shallow = copy.copy(nw)

    for candidate in (nw_shallow, nw_stdlib_shallow):
        assert candidate is not nw
        assert isinstance(candidate.components, dhnx.helpers.Dict)
        assert candidate.components is not nw.components
        assert candidate.components["pipes"] is nw.components["pipes"]
        assert candidate.sequences is not nw.sequences
        assert candidate.sequences["consumers"] is nw.sequences["consumers"]
        assert candidate.graph is nw.graph
        assert candidate.timeindex is nw.timeindex


def test_copy_deepcopy_and_subclass_and_cycle():
    class CustomThermalNetwork(dhnx.network.ThermalNetwork):
        pass

    nw = CustomThermalNetwork(dir_import)
    nw.custom_meta = {"tag": "baseline"}
    nw.results["self_ref"] = nw

    nw_deep = copy.deepcopy(nw)
    assert isinstance(nw_deep, CustomThermalNetwork)
    assert nw_deep is not nw
    assert nw_deep.results["self_ref"] is nw_deep
    nw_deep.custom_meta["tag"] = "changed"
    assert nw.custom_meta["tag"] == "baseline"
