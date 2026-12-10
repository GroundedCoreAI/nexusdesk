"""HTTP surface of the shared platform runtime.

``schemas`` holds the request/response models, ``deps`` exposes the service
groups owned by the composition root, and ``routes`` mounts the endpoints at
the shared platform prefix.
"""

from agent_platform.applications.platform_runtime.api.routes import ingress, router

__all__ = ["ingress", "router"]
