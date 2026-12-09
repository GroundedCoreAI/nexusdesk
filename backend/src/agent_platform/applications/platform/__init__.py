"""Platform API assembly.

Platform routes belong to the platform itself: they are mounted at the root of
``/api/v1`` for every entrypoint, so a business application never has to
re-register them and a new business inherits them for free.
"""
