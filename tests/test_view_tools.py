import asyncio
from itertools import pairwise

from lxml import etree

from pyarchimate_mcp_server.constants import SUPPORTED_FORMATS
from pyarchimate_mcp_server.model_manager import (
    DEFAULT_NOTE_HEIGHT,
    DEFAULT_NOTE_WIDTH,
    ArchimateModelManager,
)
from pyarchimate_mcp_server.tools import model_tools, view_tools
from tests.test_model_manager import (
    _assert_placed_on_upstream_grid,
    _build_protruding_child_view,
    _build_rich_fixture_model,
    _build_shared_corridor_model,
)

SVG_NS = "{http://www.w3.org/2000/svg}"


def _laid_out_fixture(monkeypatch):
    """Rich fixture model, laid out, wired into the view tools module."""
    manager = _build_rich_fixture_model()
    manager.auto_layout_all_views()
    monkeypatch.setattr(view_tools, "_model_manager", lambda: manager)
    return manager


def _view_nodes(container):
    """Yield every visual node in a view, including nested group members."""
    for node in container.nodes:
        yield node
        yield from _view_nodes(node)


def _geometry_snapshot(model):
    return [
        (view.uuid, node.uuid, node.x, node.y, node.w, node.h)
        for view in model.views
        for node in _view_nodes(view)
    ]


def _connection_snapshot(model):
    return [
        (
            view.uuid,
            connection.uuid,
            tuple((point.x, point.y) for point in connection.bendpoints),
        )
        for view in model.views
        for connection in view.conns
    ]


def _svg_root(path):
    return etree.fromstring(path.read_bytes())


def test_render_view_to_svg_file_writes_file_and_returns_path(tmp_path, monkeypatch):
    manager = _laid_out_fixture(monkeypatch)
    view = manager.list_views()[0]
    # Nested directory: parents must be created like export_model_to_file does.
    target = tmp_path / "diagrams" / "overview.svg"

    response = asyncio.run(view_tools.render_view_to_svg_file(view.uuid, str(target)))

    assert response["status"] == "success"
    data = response["data"]
    assert data["path"] == str(target)
    assert data["view_id"] == view.uuid
    assert data["view_name"] == "Overview"
    assert data["model_name"] == "Fixture Model"
    assert target.exists()
    assert data["bytes_written"] == target.stat().st_size
    assert data["node_count"] == len(list(_view_nodes(view)))
    assert data["connection_count"] == len(view.conns)
    assert data["width"] > 0
    assert data["height"] > 0


def test_render_view_to_svg_file_never_returns_markup_inline(tmp_path, monkeypatch):
    manager = _laid_out_fixture(monkeypatch)
    view = manager.list_views()[0]
    target = tmp_path / "overview.svg"

    response = asyncio.run(view_tools.render_view_to_svg_file(view.uuid, str(target)))

    # The markup goes to disk...
    assert "<svg" in target.read_text(encoding="utf-8")
    # ...and never into the envelope: SVG is thousands of tokens of text an
    # agent cannot see anyway.
    assert all(
        "<" not in value
        for value in response["data"].values()
        if isinstance(value, str)
    )
    assert not {"content", "svg", "markup"} & set(response["data"])


def test_svg_is_not_a_model_export_format(tmp_path, monkeypatch):
    manager = ArchimateModelManager()
    manager.create_new_model("Format Guard")
    monkeypatch.setattr(model_tools, "_model_manager", lambda: manager)

    assert "svg" not in SUPPORTED_FORMATS

    guard_path = tmp_path / "guard.svg"
    for response in (
        asyncio.run(model_tools.export_model_content("svg")),
        asyncio.run(model_tools.export_model_to_file(str(guard_path), "svg")),
    ):
        assert response["status"] == "error"
        assert response["error"]["code"] == "UnsupportedFormatError"


def test_render_view_to_svg_file_reports_unknown_view_id(tmp_path, monkeypatch):
    _laid_out_fixture(monkeypatch)
    target = tmp_path / "missing.svg"

    response = asyncio.run(view_tools.render_view_to_svg_file("id-nope", str(target)))

    assert response["status"] == "error"
    assert response["error"]["code"] == "ViewNotFoundError"
    assert "id-nope" in response["message"]
    assert not target.exists()


def test_render_view_to_svg_file_requires_loaded_model(tmp_path, monkeypatch):
    empty_manager = ArchimateModelManager()
    monkeypatch.setattr(view_tools, "_model_manager", lambda: empty_manager)
    target = tmp_path / "no-model.svg"

    response = asyncio.run(view_tools.render_view_to_svg_file("id-any", str(target)))

    assert response["status"] == "error"
    assert response["error"]["code"] == "ModelNotFoundError"
    assert not target.exists()


def test_render_view_to_svg_file_rejects_blank_path(monkeypatch):
    manager = _laid_out_fixture(monkeypatch)
    view = manager.list_views()[0]

    response = asyncio.run(view_tools.render_view_to_svg_file(view.uuid, "   "))

    assert response["status"] == "error"
    assert response["error"]["code"] == "ModelOperationError"


def test_render_view_to_svg_file_leaves_the_model_untouched(tmp_path, monkeypatch):
    manager = _laid_out_fixture(monkeypatch)
    model = manager.get_active_model()
    view = manager.list_views()[0]
    info_before = manager.get_model_info()
    geometry_before = _geometry_snapshot(model)
    connections_before = _connection_snapshot(model)

    response = asyncio.run(
        view_tools.render_view_to_svg_file(view.uuid, str(tmp_path / "overview.svg")),
    )

    assert response["status"] == "success"
    # Element/relationship/view counts, every node coordinate and size, and
    # every routed bendpoint survive the render untouched. Rendering must
    # never trigger a layout pass as a side effect.
    assert manager.get_model_info() == info_before
    assert _geometry_snapshot(model) == geometry_before
    assert _connection_snapshot(model) == connections_before


def test_rendered_svg_is_well_formed_and_labels_every_element_node(
    tmp_path,
    monkeypatch,
):
    manager = _laid_out_fixture(monkeypatch)
    view = manager.list_views()[0]
    target = tmp_path / "overview.svg"

    asyncio.run(view_tools.render_view_to_svg_file(view.uuid, str(target)))

    root = _svg_root(target)
    assert root.tag == f"{SVG_NS}svg"
    labels = {text.text for text in root.iter(f"{SVG_NS}text") if text.text}

    element_nodes = [node for node in _view_nodes(view) if node.ref is not None]
    # ArchiMate notation draws junctions as bare circles, so pyArchimate's
    # renderer emits no text for them (Archi behaves the same way).
    junctions = [
        node for node in element_nodes if node.concept.type.endswith("Junction")
    ]
    assert junctions, "fixture should exercise the unlabelled junction case"

    named_nodes = [node for node in element_nodes if node not in junctions]
    assert {node.name for node in named_nodes} == {
        "Customer",
        "Checkout",
        "Sales Service",
        "Commerce Domain",
        "Portal",
        "Cart API",
        "Order",
        "Cluster",
        "Market",
        "Growth",
    }
    assert {node.name for node in named_nodes} <= labels

    # The server's own layer bands and relationship labels reach the render.
    assert {"Motivation", "Business", "Application", "Technology & Physical"} <= labels
    assert "Influence (++)" in labels


def test_rendered_svg_draws_layer_bands_as_plain_group_frames(tmp_path, monkeypatch):
    # A layer band is a diagram-only Archi Group (cat "Container"): no concept,
    # so no ArchiMate notation icon. pyArchimate up to 2.4 fell through to its
    # element renderer and stamped a BusinessActor stick figure into every band;
    # 2.5 draws a Container as a group frame. Pins that upstream fix.
    manager = _laid_out_fixture(monkeypatch)
    view = manager.list_views()[0]
    band_labels = {
        node.label for node in view.nodes if getattr(node, "cat", None) == "Container"
    }
    assert {"Business", "Application"} <= band_labels
    target = tmp_path / "overview.svg"

    asyncio.run(view_tools.render_view_to_svg_file(view.uuid, str(target)))

    band_groups = [
        group
        for group in _svg_root(target).iter(f"{SVG_NS}g")
        if group.get("class") == "node"
        and any(
            child.tag == f"{SVG_NS}text" and child.text in band_labels
            for child in group
        )
    ]
    assert len(band_groups) == len(band_labels)
    for group in band_groups:
        own_shapes = [child.tag for child in group if child.tag != f"{SVG_NS}g"]
        assert f"{SVG_NS}path" not in own_shapes, "band drawn with a notation icon"


def test_rendered_svg_carries_layout_engine_bendpoints(tmp_path, monkeypatch):
    manager = _laid_out_fixture(monkeypatch)
    view = manager.list_views()[0]
    target = tmp_path / "overview.svg"

    asyncio.run(view_tools.render_view_to_svg_file(view.uuid, str(target)))

    def nested(connection):
        # The renderer hides a connection from a node to its own nested
        # child (Grouping containment), so its bendpoints are never drawn.
        return connection.target.parent is connection.source or (
            connection.source.parent is connection.target
        )

    bendpoints = {
        (float(point.x), float(point.y))
        for connection in view.conns
        if not nested(connection)
        for point in connection.bendpoints
    }
    assert bendpoints, "routing should bend some connections"

    intermediate_vertices = set()
    for polyline in _svg_root(target).iter(f"{SVG_NS}polyline"):
        vertices = polyline.get("points").split()
        for vertex in vertices[1:-1]:
            x, y = vertex.split(",")
            intermediate_vertices.add((float(x), float(y)))

    assert bendpoints <= intermediate_vertices


def _annotated_view_fixture(monkeypatch):
    """Two connected elements in one view, wired into the view tools module."""
    manager = ArchimateModelManager()
    manager.create_new_model("Note Tool Test")
    actor = manager.add_archimate_element("Customer", "BusinessActor")
    process = manager.add_archimate_element("Handle Payment", "BusinessProcess")
    relationship = manager.add_archimate_relationship(
        actor.uuid,
        process.uuid,
        "Triggering",
    )
    view = manager.create_view("Payment Overview")
    actor_node = manager.add_node_to_view(view.uuid, actor.uuid)
    manager.add_node_to_view(view.uuid, process.uuid)
    manager.add_connection_to_view(view.uuid, relationship.uuid)
    monkeypatch.setattr(view_tools, "_model_manager", lambda: manager)
    return manager, view, actor_node


def test_add_note_to_view_tool_returns_the_note_node_id(monkeypatch):
    _manager, view, actor_node = _annotated_view_fixture(monkeypatch)

    response = asyncio.run(
        view_tools.add_note_to_view(
            view.uuid,
            "Owned by the payments squad",
            x=600,
            y=40,
            connect_to_node_ids=[actor_node.uuid],
        ),
    )

    assert response["status"] == "success"
    data = response["data"]
    note = next(node for node in _view_nodes(view) if node.uuid == data["node_id"])
    assert note.cat == "Label"
    assert note.label == "Owned by the payments squad"
    assert len(data["connection_ids"]) == 1
    assert data["connected_node_ids"] == [actor_node.uuid]
    assert (data["x"], data["y"]) == (600, 40)
    # Pin the defaults themselves, not data against the node it came from:
    # comparing the response to note.w/note.h can never fail and leaves the
    # tool's size forwarding unverified.
    assert (data["width"], data["height"]) == (
        DEFAULT_NOTE_WIDTH,
        DEFAULT_NOTE_HEIGHT,
    )
    assert (note.w, note.h) == (DEFAULT_NOTE_WIDTH, DEFAULT_NOTE_HEIGHT)


def test_add_note_to_view_tool_forwards_an_explicit_size(monkeypatch):
    """An explicit width/height must reach the note, not the defaults."""
    _manager, view, _actor_node = _annotated_view_fixture(monkeypatch)

    response = asyncio.run(
        view_tools.add_note_to_view(
            view.uuid,
            "A wide caveat",
            x=700,
            y=120,
            width=320,
            height=140,
        ),
    )

    assert response["status"] == "success"
    data = response["data"]
    note = next(node for node in _view_nodes(view) if node.uuid == data["node_id"])
    assert (data["width"], data["height"]) == (320, 140)
    assert (note.w, note.h) == (320, 140)
    assert (note.w, note.h) != (DEFAULT_NOTE_WIDTH, DEFAULT_NOTE_HEIGHT)


def test_add_note_to_view_tool_rejects_blank_text(monkeypatch):
    _manager, view, _actor_node = _annotated_view_fixture(monkeypatch)

    response = asyncio.run(view_tools.add_note_to_view(view.uuid, "   ", x=0, y=0))

    assert response["status"] == "error"
    assert response["error"]["code"] == "INVALID_NOTE_TEXT"
    assert [node for node in _view_nodes(view) if node.cat == "Label"] == []


def test_add_note_to_view_tool_reports_unknown_connect_targets(monkeypatch):
    _manager, view, actor_node = _annotated_view_fixture(monkeypatch)

    response = asyncio.run(
        view_tools.add_note_to_view(
            view.uuid,
            "Points at a ghost",
            x=0,
            y=400,
            connect_to_node_ids=[actor_node.uuid, "id-ghost"],
        ),
    )

    assert response["status"] == "error"
    assert response["error"]["code"] == "ModelOperationError"
    assert response["error"]["details"]["unknown_ids"] == ["id-ghost"]
    assert [node for node in _view_nodes(view) if node.cat == "Label"] == []


def test_rendered_svg_includes_note_text(tmp_path, monkeypatch):
    _manager, view, actor_node = _annotated_view_fixture(monkeypatch)
    asyncio.run(
        view_tools.add_note_to_view(
            view.uuid,
            "Retire in FY27",
            x=600,
            y=40,
            connect_to_node_ids=[actor_node.uuid],
        ),
    )
    target = tmp_path / "annotated.svg"

    response = asyncio.run(view_tools.render_view_to_svg_file(view.uuid, str(target)))

    assert response["status"] == "success"
    labels = {
        text.text for text in _svg_root(target).iter(f"{SVG_NS}text") if text.text
    }
    assert "Retire in FY27" in labels


# Three elements plus the two layer bands the fixture's two layers earn.
FLAT_FIXTURE_NODE_COUNT = 5
FLAT_FIXTURE_CONNECTION_COUNT = 2
# Business and Application: the two layers the fixture elements occupy.
FLAT_FIXTURE_BAND_COUNT = 2


def _flat_engine_fixture(monkeypatch):
    """Flat view of default-sized nodes wired into the view tools module."""
    manager = ArchimateModelManager()
    manager.create_new_model("Engine Envelope Test")
    actor = manager.add_archimate_element("Customer", "BusinessActor")
    process = manager.add_archimate_element("Handle Payment", "BusinessProcess")
    component = manager.add_archimate_element("Payment Engine", "ApplicationComponent")
    manager.add_archimate_relationship(actor.uuid, process.uuid, "Triggering")
    manager.add_archimate_relationship(component.uuid, process.uuid, "Serving")
    view = manager.create_view("Payment Overview")
    for element in (actor, process, component):
        manager.add_node_to_view(view.uuid, element.uuid)
    manager.connect_visible_relationships(view.uuid)
    monkeypatch.setattr(view_tools, "_model_manager", lambda: manager)
    return manager, view


def test_auto_layout_view_tool_accepts_the_pyarchimate_engine(monkeypatch):
    _, view = _flat_engine_fixture(monkeypatch)

    response = asyncio.run(
        view_tools.auto_layout_view(
            view.uuid,
            layout_engine="pyarchimate",
            detail="full",
        ),
    )

    assert response["status"] == "success"
    nodes = response["data"]["nodes"]
    _assert_placed_on_upstream_grid(view.nodes, expected_count=len(nodes))
    # No layer bands: every node still maps to a real element.
    assert all(node["element_id"] for node in nodes)


def test_auto_layout_view_tool_reports_engine_suggestions(monkeypatch):
    _, view = _flat_engine_fixture(monkeypatch)

    response = asyncio.run(
        view_tools.auto_layout_view(view.uuid, layout_engine="pyarchmate"),
    )

    assert response["status"] == "error"
    assert response["error"]["code"] == "ModelOperationError"
    assert response["error"]["details"]["suggestions"] == ["pyarchimate"]
    assert "Supported engines: internal, pyarchimate" in response["message"]


def test_auto_layout_view_tool_surfaces_the_suitability_guard(monkeypatch):
    manager, _ = _flat_engine_fixture(monkeypatch)
    view = _build_protruding_child_view(manager, parent_type="Node")

    response = asyncio.run(
        view_tools.auto_layout_view(view.uuid, layout_engine="pyarchimate"),
    )

    assert response["status"] == "error"
    assert response["error"]["code"] == "ModelOperationError"
    details = response["error"]["details"]
    assert details["remedy"] == "internal"
    assert [node["element_name"] for node in details["protruding_nodes"]] == [
        "Platform",
    ]


def test_export_tools_reject_a_bad_engine_even_without_auto_layout(monkeypatch):
    manager, _ = _flat_engine_fixture(monkeypatch)
    monkeypatch.setattr(model_tools, "_model_manager", lambda: manager)

    response = asyncio.run(
        model_tools.export_model_content(auto_layout=False, layout_engine="nonsense"),
    )

    assert response["status"] == "error"
    assert response["error"]["code"] == "ModelOperationError"
    assert "Unsupported layout engine" in response["message"]


def test_export_tools_apply_the_pyarchimate_engine_to_every_view(monkeypatch):
    manager, view = _flat_engine_fixture(monkeypatch)
    monkeypatch.setattr(model_tools, "_model_manager", lambda: manager)

    response = asyncio.run(
        model_tools.export_model_content(
            auto_layout=True,
            layout_engine="pyarchimate",
        ),
    )

    assert response["status"] == "success"
    assert response["data"]["layout_engine"] == "pyarchimate"
    _assert_placed_on_upstream_grid(view.nodes, expected_count=3)


def test_export_model_to_file_applies_the_pyarchimate_engine(tmp_path, monkeypatch):
    manager, view = _flat_engine_fixture(monkeypatch)
    monkeypatch.setattr(model_tools, "_model_manager", lambda: manager)
    target = tmp_path / "payments.archimate"

    response = asyncio.run(
        model_tools.export_model_to_file(
            str(target),
            auto_layout=True,
            layout_engine="pyarchimate",
        ),
    )

    assert response["status"] == "success"
    assert response["data"]["layout_engine"] == "pyarchimate"
    assert target.exists()
    _assert_placed_on_upstream_grid(view.nodes, expected_count=3)
    # The engine is a per-call choice: it must not reach the written file.
    assert "pyarchimate" not in target.read_text(encoding="utf-8").lower()


def test_create_view_retry_succeeds_after_a_rejected_viewpoint(monkeypatch):
    """A rejected viewpoint must leave the view_id free for the retry."""
    manager = ArchimateModelManager()
    manager.create_new_model("Viewpoint Retry Envelope Test")
    monkeypatch.setattr(view_tools, "_model_manager", lambda: manager)

    rejected = asyncio.run(
        view_tools.create_view(
            name="1. Business Process View",
            view_id="id-view-business",
            viewpoint="business_process",
        ),
    )

    assert rejected["status"] == "error"
    assert "layered" in rejected["error"]["details"]["supported_archi_viewpoint_ids"]
    assert manager.get_view_by_id("id-view-business") is None

    retried = asyncio.run(
        view_tools.create_view(
            name="1. Business Process View",
            view_id="id-view-business",
            viewpoint="business_process_cooperation",
        ),
    )

    assert retried["status"] == "success"
    assert retried["data"]["id"] == "id-view-business"
    assert retried["data"]["properties"]["viewpoint"] == "business_process_cooperation"


def test_auto_layout_view_summary_drops_geometry_but_keeps_the_canvas(monkeypatch):
    _, view = _flat_engine_fixture(monkeypatch)

    summary = asyncio.run(view_tools.auto_layout_view(view.uuid))["data"]
    full = asyncio.run(view_tools.auto_layout_view(view.uuid, detail="full"))["data"]

    assert "nodes" not in summary
    assert "connections" not in summary
    assert summary["node_count"] == len(full["nodes"]) == FLAT_FIXTURE_NODE_COUNT
    assert (
        summary["connection_count"]
        == len(full["connections"])
        == FLAT_FIXTURE_CONNECTION_COUNT
    )
    # Placing a note afterwards needs free canvas, which needs the box.
    node_right = max(node["x"] + node["width"] for node in full["nodes"])
    node_bottom = max(node["y"] + node["height"] for node in full["nodes"])
    bounds = summary["bounds"]
    assert bounds["x"] == min(node["x"] for node in full["nodes"])
    assert bounds["y"] == min(node["y"] for node in full["nodes"])
    assert bounds["x"] + bounds["width"] == node_right
    assert bounds["y"] + bounds["height"] == node_bottom
    assert summary["id"] == full["id"]
    assert summary["name"] == full["name"]


def test_auto_layout_view_rejects_an_unknown_detail_level(monkeypatch):
    _, view = _flat_engine_fixture(monkeypatch)

    response = asyncio.run(view_tools.auto_layout_view(view.uuid, detail="sumary"))

    assert response["status"] == "error"
    assert "summary" in response["error"]["details"]["suggestions"]


def _single_layer_fixture(monkeypatch):
    """View whose nodes all sit in one ArchiMate layer."""
    manager = ArchimateModelManager()
    manager.create_new_model("Single Layer Test")
    first = manager.add_archimate_element("Handle Payment", "BusinessProcess")
    second = manager.add_archimate_element("Settle Payment", "BusinessProcess")
    manager.add_archimate_relationship(first.uuid, second.uuid, "Triggering")
    view = manager.create_view("Business Only")
    for element in (first, second):
        manager.add_node_to_view(view.uuid, element.uuid)
    manager.connect_visible_relationships(view.uuid)
    monkeypatch.setattr(view_tools, "_model_manager", lambda: manager)
    return manager, view


def test_auto_layout_view_reports_the_bands_it_created(monkeypatch):
    _, view = _flat_engine_fixture(monkeypatch)

    data = asyncio.run(view_tools.auto_layout_view(view.uuid))["data"]

    assert data["layer_bands_created"] == FLAT_FIXTURE_BAND_COUNT
    assert data["layer_bands_reason"] is None


def test_auto_layout_view_says_why_a_single_layer_view_got_no_bands(monkeypatch):
    _, view = _single_layer_fixture(monkeypatch)

    data = asyncio.run(view_tools.auto_layout_view(view.uuid))["data"]

    assert data["layer_bands_created"] == 0
    assert data["layer_bands_reason"] == "single_layer_view"


def test_auto_layout_view_reports_bands_lost_between_two_calls(monkeypatch):
    manager, view = _flat_engine_fixture(monkeypatch)

    banded = asyncio.run(view_tools.auto_layout_view(view.uuid))["data"]
    assert banded["layer_bands_created"] == FLAT_FIXTURE_BAND_COUNT

    # Drop the Application layer, leaving a single-layer view that used
    # to carry bands: the outcome must reflect now, not history.
    component = next(
        element
        for element in manager.list_elements()
        if element.type == "ApplicationComponent"
    )
    manager.delete_element(component.uuid)

    data = asyncio.run(view_tools.auto_layout_view(view.uuid))["data"]

    assert data["layer_bands_created"] == 0
    assert data["layer_bands_reason"] == "single_layer_view"


def test_auto_layout_view_reports_bands_declined_by_request_and_engine(monkeypatch):
    _, view = _flat_engine_fixture(monkeypatch)

    opted_out = asyncio.run(
        view_tools.auto_layout_view(view.uuid, layer_bands=False),
    )["data"]
    upstream = asyncio.run(
        view_tools.auto_layout_view(view.uuid, layout_engine="pyarchimate"),
    )["data"]

    assert opted_out["layer_bands_created"] == 0
    assert opted_out["layer_bands_reason"] == "not_requested"
    assert upstream["layer_bands_created"] == 0
    assert upstream["layer_bands_reason"] == "engine_does_not_support_bands"


def test_auto_route_view_tool_summary_and_full_shapes(monkeypatch):
    manager, view = _build_shared_corridor_model(stacks=2)
    manager.auto_layout_view(view.uuid)
    monkeypatch.setattr(view_tools, "_model_manager", lambda: manager)

    summary = asyncio.run(view_tools.auto_route_view(view.uuid))
    full = asyncio.run(view_tools.auto_route_view(view.uuid, detail="full"))

    assert summary["status"] == "success"
    data = summary["data"]
    assert data["view_id"] == view.uuid
    assert data["connection_count"] == len(view.conns)
    assert data["routed_count"] + data["skipped_count"] == len(view.conns)
    assert data["skipped_count"] == len(data["skipped_connection_ids"])
    assert isinstance(data["warnings"], list)
    assert "routed_connection_ids" not in data
    assert sorted(full["data"]["routed_connection_ids"]) == sorted(
        connection.uuid
        for connection in view.conns
        if connection.uuid not in data["skipped_connection_ids"]
    )


def test_auto_route_view_tool_rejects_an_unknown_view_and_changes_nothing(
    monkeypatch,
):
    manager, view = _build_shared_corridor_model(stacks=2)
    manager.auto_layout_view(view.uuid)
    monkeypatch.setattr(view_tools, "_model_manager", lambda: manager)
    before = manager.get_model_content_as_string(output_format="archi")

    response = asyncio.run(view_tools.auto_route_view("id-no-such-view"))

    assert response["status"] == "error"
    assert response["error"]["code"] == "ViewNotFoundError"
    assert manager.get_model_content_as_string(output_format="archi") == before


def test_auto_route_view_tool_rejects_a_bad_detail_before_routing(monkeypatch):
    manager, view = _build_shared_corridor_model(stacks=2)
    manager.auto_layout_view(view.uuid)
    monkeypatch.setattr(view_tools, "_model_manager", lambda: manager)
    before = {
        connection.uuid: [(p.x, p.y) for p in connection.bendpoints]
        for connection in view.conns
    }

    response = asyncio.run(view_tools.auto_route_view(view.uuid, detail="verbose"))

    assert response["status"] == "error"
    assert response["error"]["code"] == "ModelOperationError"
    assert {
        connection.uuid: [(p.x, p.y) for p in connection.bendpoints]
        for connection in view.conns
    } == before


def test_auto_layout_view_summary_reports_the_routing_outcome(monkeypatch):
    manager, view = _build_shared_corridor_model(stacks=2)
    monkeypatch.setattr(view_tools, "_model_manager", lambda: manager)

    summary = asyncio.run(view_tools.auto_layout_view(view.uuid))
    full = asyncio.run(view_tools.auto_layout_view(view.uuid, detail="full"))

    routing = summary["data"]["routing"]
    assert routing["router"] == "pyarchimate"
    assert routing["error"] is None
    assert routing["connection_count"] == len(view.conns)
    assert routing["routed_count"] == len(view.conns)
    assert routing["skipped_connection_ids"] == []
    assert isinstance(routing["warning_count"], int)
    assert "warnings" not in routing
    assert len(full["data"]["routing"]["routed_connection_ids"]) == len(view.conns)
    assert isinstance(full["data"]["routing"]["warnings"], list)


def test_auto_layout_view_keeps_the_placement_when_routing_fails(monkeypatch):
    """A router failure is reported, not raised: placement is worth keeping."""
    from pyArchimate.view.layout import LayoutResult

    from pyarchimate_mcp_server import layout as layout_module

    manager, view = _build_shared_corridor_model(stacks=2)
    monkeypatch.setattr(view_tools, "_model_manager", lambda: manager)

    def fail(route_view, _config):
        route_view.conns[0].add_bendpoint(layout_module.Point(5.0, 5.0))
        return LayoutResult(
            success=False,
            view_id=route_view.uuid,
            algorithm_used="auto_route",
            elements_processed=0,
            connections_processed=0,
            layout_time_ms=0.0,
            error_message="boom",
        )

    monkeypatch.setattr(layout_module, "auto_route", fail)

    response = asyncio.run(view_tools.auto_layout_view(view.uuid))

    assert response["status"] == "success"
    assert "routing failed" in response["message"]
    routing = response["data"]["routing"]
    assert "boom" in routing["error"]
    assert routing["routed_count"] == 0
    assert sorted(routing["skipped_connection_ids"]) == sorted(
        connection.uuid for connection in view.conns
    )
    # Straight lines, not a half-written route.
    assert all(not connection.bendpoints for connection in view.conns)


def test_coverage_view_keeps_straight_lines():
    """The coverage view is validator scaffolding, not a diagram to read."""
    from pyarchimate_mcp_server import layout as layout_module

    manager = ArchimateModelManager()
    manager.create_new_model("Coverage Routing Test")
    elements = [
        manager.add_archimate_element(f"Component {index}", "ApplicationComponent")
        for index in range(4)
    ]
    for source, target in pairwise(elements):
        manager.add_archimate_relationship(source.uuid, target.uuid, "Flow")

    manager.ensure_all_relationships_in_views()

    coverage = next(
        view for view in manager.list_views() if layout_module.is_coverage_view(view)
    )
    assert coverage.conns
    assert all(not connection.bendpoints for connection in coverage.conns)
