"""Pair using a temporary code. Only a hash of the gateway credential leaves setup."""
import hashlib
import re
import secrets
import aiohttp
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers import selector
from . import DOMAIN
from .bridge import origin, call_local


def password():
    return selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD))


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def exchange(self, action):
        async with async_get_clientsession(self.hass).post(
            self.target + "/modul.php?modul=homematic&modulkat=ha_pair",
            json={"action":action,"code":self.code,"device_hash":self.digest,"controls":self.settings["controls"]},
            timeout=aiohttp.ClientTimeout(total=12),allow_redirects=False
        ) as resp:
            if resp.status!=200:
                raise ValueError("pairing")
            data = await resp.json(content_type=None)
            if not isinstance(data,dict) or not re.fullmatch(r"ha_[0-9a-f]{32}",data.get("gateway","")):
                raise ValueError("pairing")
            return data

    async def async_step_user(self,user_input=None):
        errors={}
        if user_input is not None:
            try:
                self.target=origin(user_input["target"].strip())
                self.code=user_input["code"].strip().lower()
                self.settings={"target":self.target,"local":origin(user_input["local"].strip(),True),
                               "token":user_input["token"].strip(),"controls":user_input["controls"]}
                if self.target==self.settings["local"] or not self.settings["token"]:
                    raise ValueError("invalid_host")
                status,_,_=await call_local(async_get_clientsession(self.hass),self.settings,"GET","",None)
                if status!=200:
                    errors["base"]="invalid_auth"
                else:
                    self.settings["device"]=secrets.token_hex(32)
                    self.digest=hashlib.sha256(self.settings["device"].encode()).hexdigest()
                    reply=await self.exchange("claim")
                    self.settings["gateway"]=reply["gateway"]
                    await self.async_set_unique_id(reply["gateway"])
                    self._abort_if_unique_id_configured()
                    return await self.async_step_confirm()
            except (ValueError,TypeError,aiohttp.ClientError,OSError,TimeoutError):
                errors["base"]="cannot_connect"
        return self.async_show_form(step_id="user",errors=errors,data_schema=vol.Schema({
            vol.Required("target",default="https://portal.tricoma.energy"):str,
            vol.Required("code"):password(),
            vol.Required("local",default="http://127.0.0.1:8123"):str,
            vol.Required("token"):password(),
            vol.Required("controls",default=False):bool,
        }))

    async def async_step_confirm(self,user_input=None):
        errors={}
        if user_input is not None:
            try:
                data=await self.exchange("check")
                if data["gateway"]==self.settings["gateway"] and data.get("approved") is True:
                    return self.async_create_entry(title="tricoma.energy · "+self.target.split("://")[1],data=self.settings)
                errors["base"]="pending"
            except (ValueError,TypeError,aiohttp.ClientError,OSError,TimeoutError):
                errors["base"]="cannot_connect"
        return self.async_show_form(step_id="confirm",data_schema=vol.Schema({}),errors=errors,
                                    description_placeholders={"pin":self.digest[:8].upper()})
