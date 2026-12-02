from flask import jsonify

class ApiError(Exception):
    def __init__(self, message, status=400, code="invalid_request"):
        self.message, self.status, self.code = message, status, code

def success(data=None, meta=None, status=200):
    return jsonify(success=True, data=data, error=None, meta=meta or {}), status
