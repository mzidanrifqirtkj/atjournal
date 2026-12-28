import httpx
import respx
from mcp import Client

from atjournal.server import mcp

FAKE = "10.9999/palsu.123"


async def test_server_exposes_tools_and_instructions(tmp_path, monkeypatch):
    monkeypatch.setenv("ATJOURNAL_DATA_DIR", str(tmp_path))
    async with Client(mcp) as client:
        assert client.instructions and "search_papers" in client.instructions
        tools = {t.name for t in (await client.list_tools()).tools}
        assert tools == {
            "panduan_cari_artikel", "peringkat_artikel", "cek_jurnal", "simpan_sitasi",
            "cari_garuda", "artikel_terkait",
        }


async def test_guide_tool_returns_workflow(tmp_path, monkeypatch):
    # Claude Desktop may not pass server instructions to the model, so the same
    # workflow is also served through a tool whose description says to call it first.
    monkeypatch.setenv("ATJOURNAL_DATA_DIR", str(tmp_path))
    async with Client(mcp) as client:
        tools = {t.name: t for t in (await client.list_tools()).tools}
        assert "panduan_cari_artikel" in tools["peringkat_artikel"].description
        result = await client.call_tool("panduan_cari_artikel", {})
        text = result.content[0].text
        assert "search_papers" in text and "simpan_sitasi" in text


@respx.mock
async def test_tool_call_marks_fake_doi(tmp_path, monkeypatch):
    monkeypatch.setenv("ATJOURNAL_DATA_DIR", str(tmp_path))
    respx.get("https://api.openalex.org/works").mock(
        return_value=httpx.Response(200, json={"results": []})
    )
    respx.get(f"https://api.crossref.org/works/{FAKE}").mock(return_value=httpx.Response(404))
    respx.get(f"https://doi.org/api/handles/{FAKE}").mock(return_value=httpx.Response(404, json={"responseCode": 100}))
    async with Client(mcp) as client:
        result = await client.call_tool("peringkat_artikel", {"dois": [FAKE]})
        assert not result.is_error
        data = result.structured_content
        assert data["results"][0]["verified"] is False
