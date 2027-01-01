"""Python client for the authenticated local bridge."""
import http.client
import json


class ShizuPy:
    def pair(self):
        from . import pair
        pair("client")

    def _open(self, path, method="GET", body=None):
        from . import HOST, PORT, context
        conn = http.client.HTTPSConnection(HOST, PORT, context=context("client"), timeout=300)
        try:
            headers = {"Content-Type": "application/json"} if body is not None else {}
            conn.request(method, path, body=body, headers=headers)
            response = conn.getresponse()
            if response.status != 200:
                try:
                    detail = json.loads(response.read()).get("error", response.reason)
                except (ValueError, AttributeError):
                    detail = response.reason
                raise RuntimeError(f"{response.status} {detail}")
            return conn, response
        except BaseException:
            conn.close()
            raise

    def _get(self, path):
        conn, response = self._open(path)
        try:
            return json.loads(response.read())
        finally:
            conn.close()

    def _post(self, path, data):
        conn, response = self._open(path, "POST", json.dumps(data).encode("utf-8"))
        try:
            return json.loads(response.read())
        finally:
            conn.close()

    def status(self):
        return self._get("/status")

    def contacts(self):
        return self._get("/contacts")

    def apps(self):
        return self._get("/apps")

    def sources(self):
        return self._get("/contacts/sources")

    def get_apps(self):
        return self._get("/apps/info")

    def app_info(self, package):
        from .apps import get_app_info
        return get_app_info(package, self)

    def export_apk(self, package, destination):
        from .apps import export_apk
        return export_apk(package, destination, self)

