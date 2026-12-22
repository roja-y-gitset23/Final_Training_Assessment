from app.connectors.client import ApiClient


def crm(tenant_id: int):
    client, offset = ApiClient(tenant_id, "authorization_code"), 0
    while items := client.get("/crm/contacts", offset=offset, limit=2)["items"]:
        yield from items
        offset += len(items)


def tickets(tenant_id: int):
    client, cursor = ApiClient(tenant_id, "client_credentials"), 0
    while cursor is not None:
        page = client.get("/tickets", cursor=cursor)
        yield from page["items"]
        cursor = page["next_cursor"]


def drive(tenant_id: int):
    yield from ApiClient(tenant_id, "client_credentials").get("/drive/files")["items"]


SOURCES = {"crm": crm, "tickets": tickets, "drive": drive}