function handler(event) {
  var request = event.request;
  var headers = request.headers;
  var expected = "__AUTH__";

  if (!headers.authorization || headers.authorization.value !== expected) {
    return {
      statusCode: 401,
      statusDescription: "Unauthorized",
      headers: { "www-authenticate": { value: 'Basic realm="Sourcia", charset="UTF-8"' } },
    };
  }
  return request;
}