"""Accessors for the service groups owned by the application composition root."""


def groups(request):
    return request.app.state.runtime.groups


def runtime(request):
    return groups(request).runtime


def tool_services(request):
    return groups(request).tools


def business(request):
    return groups(request).business


def application(request):
    return groups(request).application
