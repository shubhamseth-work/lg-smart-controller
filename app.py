import asyncio
import os
import uuid
import traceback

from aiohttp import ClientSession
from dotenv import load_dotenv

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse

from fastapi.templating import Jinja2Templates

from thinqconnect.thinq_api import ThinQApi
from thinqconnect import AirConditionerDevice


load_dotenv()


PAT = os.getenv("LG_THINQ_PAT")
COUNTRY = os.getenv("LG_THINQ_COUNTRY", "IN")


app = FastAPI(title="LG AC Control Center")


templates = Jinja2Templates(directory="templates")


# ---------------------------------------------------------
# ThinQ API
# ---------------------------------------------------------


async def create_thinq_api():

    if not PAT:
        raise RuntimeError("LG_THINQ_PAT is missing from .env")

    session = ClientSession()

    api = ThinQApi(
        session=session,
        access_token=PAT,
        country_code=COUNTRY,
        client_id=str(uuid.uuid4()),
    )

    return api, session


# ---------------------------------------------------------
# Get all devices
# ---------------------------------------------------------


async def get_devices():

    api, session = await create_thinq_api()

    try:

        devices = await api.async_get_device_list()

        return devices

    finally:

        await session.close()


# ---------------------------------------------------------
# Normalize LG device response
# ---------------------------------------------------------


def normalize_device(device):

    info = device.get("deviceInfo", {})

    return {
        "id": device.get("deviceId"),
        "alias": info.get("alias", "Unnamed Device"),
        "model": info.get("modelName", "Unknown Model"),
        "type": info.get("deviceType", "Unknown"),
        "reportable": info.get("reportable", False),
    }


# ---------------------------------------------------------
# Build AirConditionerDevice
# ---------------------------------------------------------


async def create_ac_device(api, device):

    device_id = device["deviceId"]

    info = device.get("deviceInfo", {})

    profile = await api.async_get_device_profile(device_id=device_id)

    ac = AirConditionerDevice(
        thinq_api=api,
        device_id=device_id,
        device_type=info.get("deviceType", "DEVICE_AIR_CONDITIONER"),
        model_name=info.get("modelName", ""),
        alias=info.get("alias", ""),
        reportable=info.get("reportable", False),
        group_id="",
        profile=profile,
    )

    return ac


# ---------------------------------------------------------
# Dashboard
# ---------------------------------------------------------


@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):

    try:

        raw_devices = await get_devices()

        devices = []

        for device in raw_devices:

            normalized = normalize_device(device)

            devices.append(normalized)

        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context={
                "request": request,
                "devices": devices,
            },
        )

    except Exception:

        traceback.print_exc()

        return HTMLResponse(
            content=f"""
            <h1>LG ThinQ Error</h1>
            <pre>
            {traceback.format_exc()}
            </pre>
            """,
            status_code=500,
        )


# ---------------------------------------------------------
# Get devices API
# ---------------------------------------------------------


@app.get("/api/devices")
async def api_devices():

    try:

        raw_devices = await get_devices()

        devices = [normalize_device(device) for device in raw_devices]

        return {
            "success": True,
            "devices": devices,
        }

    except Exception as e:

        traceback.print_exc()

        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": str(e),
            },
        )


# ---------------------------------------------------------
# REAL POWER CONTROL
# ---------------------------------------------------------


@app.post("/api/devices/power")
async def power_devices(request: Request):

    data = await request.json()

    device_ids = data.get("device_ids", [])

    power = data.get("power")

    if not device_ids:

        return JSONResponse(
            status_code=400, content={"success": False, "error": "No devices selected"}
        )

    if power not in ["ON", "OFF"]:

        return JSONResponse(
            status_code=400,
            content={"success": False, "error": "Power must be ON or OFF"},
        )

    api, session = await create_thinq_api()

    results = []

    try:

        raw_devices = await api.async_get_device_list()

        device_map = {device["deviceId"]: device for device in raw_devices}

        # -------------------------------------------------
        # Execute command for every selected device
        # -------------------------------------------------

        for device_id in device_ids:

            device = device_map.get(device_id)

            if not device:

                results.append(
                    {
                        "device_id": device_id,
                        "success": False,
                        "error": "Device not found",
                    }
                )

                continue

            info = device.get("deviceInfo", {})

            # Only allow AC devices

            if info.get("deviceType") != "DEVICE_AIR_CONDITIONER":

                results.append(
                    {
                        "device_id": device_id,
                        "success": False,
                        "error": "Device is not an air conditioner",
                    }
                )

                continue

            try:

                ac = await create_ac_device(api, device)

                operation = "POWER_ON" if power == "ON" else "POWER_OFF"

                print(f"Sending {operation} " f"to {info.get('alias')}")

                # REAL LG THINQ COMMAND

                response = await ac.set_air_con_operation_mode(operation)

                results.append(
                    {
                        "device_id": device_id,
                        "alias": info.get("alias", ""),
                        "success": True,
                        "power": power,
                        "response": response,
                    }
                )

            except Exception as e:

                traceback.print_exc()

                results.append(
                    {
                        "device_id": device_id,
                        "alias": info.get("alias", ""),
                        "success": False,
                        "error": str(e),
                    }
                )

        successful = sum(1 for result in results if result["success"])

        return {
            "success": successful > 0,
            "requested": len(device_ids),
            "successful": successful,
            "results": results,
        }

    finally:

        await session.close()
