"""Exercise Home Assistant setup and reconfiguration with a simulated controller."""

import pytest
import voluptuous as vol
from homeassistant.config_entries import SOURCE_RECONFIGURE, SOURCE_USER
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.waterkotte_resuemat import ResuematConfigEntry
from custom_components.waterkotte_resuemat.const import DOMAIN
from tests.conftest import HOST, PORT, Controller

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


@pytest.mark.parametrize(
    ("failure", "errors"),
    [
        ("invalid_ip", {CONF_HOST: "invalid_ip"}),
        ("offline", {"base": "cannot_connect"}),
        ("firmware", {"base": "unsupported_firmware"}),
    ],
)
async def test_setup_error(
    hass: HomeAssistant, controller: Controller, failure: str, errors: dict[str, str]
) -> None:
    """Distinguish invalid addresses, connection failures, and firmware versions."""
    flow = hass.config_entries.flow
    step = await flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert step["type"] is FlowResultType.FORM
    host = HOST
    if failure == "invalid_ip":
        host = "example.invalid"
    elif failure == "offline":
        controller.connection_error = True
    else:
        controller.data[:2] = b"\x00\x01"
    result = await flow.async_configure(
        step["flow_id"], {CONF_HOST: host, CONF_PORT: PORT}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == errors
    assert not hass.config_entries.async_entries(DOMAIN)
    if failure == "invalid_ip":
        assert not controller.connections


@pytest.mark.parametrize("port", [0, 65536])
async def test_port_range(hass: HomeAssistant, port: int) -> None:
    """Reject out-of-range TCP ports before attempting a connection."""
    step = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert step["type"] is FlowResultType.FORM
    schema = step["data_schema"]
    assert schema is not None
    with pytest.raises(vol.Invalid):
        schema({CONF_HOST: HOST, CONF_PORT: port})


async def test_duplicate_endpoint(
    hass: HomeAssistant, controller: Controller, entry: ResuematConfigEntry
) -> None:
    """Use the validated endpoint and prevent duplicates without extra I/O."""
    assert entry.data == {CONF_HOST: HOST, CONF_PORT: PORT}
    assert entry.title == f"{HOST}:{PORT}"
    assert set(controller.connections) == {(HOST, PORT)}
    connections = len(controller.connections)
    flow = hass.config_entries.flow
    step = await flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await flow.async_configure(
        step["flow_id"], {CONF_HOST: HOST, CONF_PORT: PORT}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert len(controller.connections) == connections


async def test_reconfigure(
    hass: HomeAssistant, controller: Controller, entry: ResuematConfigEntry
) -> None:
    """Normalize an IPv6 address and reload the same entry with the new endpoint."""
    flow = hass.config_entries.flow
    step = await flow.async_init(
        DOMAIN, context={"source": SOURCE_RECONFIGURE, "entry_id": entry.entry_id}
    )
    assert step["type"] is FlowResultType.FORM
    result = await flow.async_configure(
        step["flow_id"], {CONF_HOST: " 2001:0db8::4 ", CONF_PORT: 4002}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert hass.config_entries.async_entries(DOMAIN) == [entry]
    assert entry.data == {CONF_HOST: "2001:db8::4", CONF_PORT: 4002}
    assert entry.title == "[2001:db8::4]:4002"
    assert controller.connections[-1] == ("2001:db8::4", 4002)
