import httpx

HEADERS = {
    "accept": "application/json", "accept-language": "en",
    "content-type": "application/json",
}


class APIClient:
    def __init__(self, base_url="http://127.0.0.1:9012", transport=None):
        self.http = transport if transport is not None else httpx.Client(
            base_url=base_url, timeout=100,
        )

    def close(self):
        self.http.close()

    def request(self, method, route, **kwargs):
        response = self.http.request(method, route, headers=HEADERS, **kwargs)
        response.raise_for_status()
        return response.json()

    def api_store_entity(self, identifier, **fields):
        return self.request("PUT", f"/api/store-entity/{identifier}",
                            params=fields)

    def api_show_entity(self, **filters):
        return self.request("GET", "/api/show-entity", params=filters)

    def api_retrieve_entity(self, identifier):
        return self.request("GET", "/api/retrieve-entity",
                            params={"id": identifier})

    def api_store_instruction(self, identifier, argument, **fields):
        return self.request("PUT", f"/api/store-instruction/{identifier}",
                            params=dict(fields, argument=argument))

    def api_show_instruction(self, entity, **filters):
        return self.request("GET", f"/api/show-instruction/{entity}",
                            params=filters)

    def api_retrieve_instruction(self, identifier):
        return self.request("GET", "/api/retrieve-instruction",
                            params={"id": identifier})

    def api_show_reply(self, instruction, **filters):
        return self.request("GET", f"/api/show-reply/{instruction}",
                            params=filters)

    def api_retrieve_reply(self, identifier):
        return self.request("GET", "/api/retrieve-reply",
                            params={"id": identifier})

    def api_show_report(self):
        return self.request("GET", "/api/show-report")
