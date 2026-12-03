"""
Graph API router.
"""

from fastapi import Depends
from fastapi.routing import APIRouter

from talleyrand.features.auth_jwt import router as auth_app
from talleyrand.features.graph import graph_naming
from talleyrand.features.graph import routes_graph as gr
from talleyrand.features.rate_limit.service import per_user_rate_limit

router = APIRouter(prefix="/graph", tags=["graph"])


# The accounts a case can be worked on with. Declared before /{graph_id} so
# that "people" is not taken for a case id.
router.add_api_route("/people", gr.list_people, methods=["GET"])
# What other people have flagged for the caller, across their cases. Before
# /{graph_id} for the same reason.
router.add_api_route("/flags", gr.list_flags_for_me, methods=["GET"])
router.add_api_route("/{graph_id}", gr.save, methods=["PUT"])
router.add_api_route("/{graph_id}", gr.get, methods=["GET"])
router.add_api_route("/{graph_id}", gr.delete, methods=["DELETE"])
router.add_api_route("/{graph_id}/rename", gr.rename, methods=["PATCH"])
# Working on a case with other people: the owner sets the members, a member
# may leave.
router.add_api_route("/{graph_id}/members", gr.get_members, methods=["GET"])
router.add_api_route("/{graph_id}/members", gr.set_members, methods=["PUT"])
router.add_api_route("/{graph_id}/members/me", gr.leave, methods=["DELETE"])
router.add_api_route("/", gr.get_all_metadata, methods=["GET"])
router.add_api_route("/", gr.create_new, methods=["POST"])
# Creating a case from a file is its own endpoint, not a save of one: a save
# never creates, so that a stale one can't put back a deleted case.
router.add_api_route("/import", gr.import_case, methods=["POST"])

# Auto-naming loads the whole case and makes an OpenAI call, so it gets a
# per-account cap like every other LLM-backed endpoint; the app only fires it
# automatically (never in a loop), so the limit is far above legitimate use.
router.add_api_route(
    "/{graph_id}/generate-name",
    graph_naming.generate_name,
    methods=["POST"],
    dependencies=[
        Depends(auth_app.require_auth),
        Depends(per_user_rate_limit("naming", per_minute=20)),
    ],
)
