import logging

logger = logging.getLogger('socialmedia.access')


class AccessLogMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        logger.info('%s %r %s', request.method, request.path, response.status_code)
        return response
