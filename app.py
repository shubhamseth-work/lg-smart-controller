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

# ---------------------------------------------------------
# CONTROL AC MODE / FAN SPEED
# ---------------------------------------------------------

@app.post("/api/devices/control")
async def control_device(request: Request):

    data = await request.json()

    device_id = data.get("device_id")
    control = data.get("control")
    value = data.get("value")

    if not device_id:
        return JSONResponse(
            status_code=400,
            content={
                "success": False,
                "error": "Device ID is required"
            }
        )

    if control not in ["mode", "fan_speed"]:
        return JSONResponse(
            status_code=400,
            content={
                "success": False,
                "error": "Invalid control"
            }
        )

    api, session = await create_thinq_api()

    try:

        raw_devices = await api.async_get_device_list()

        device_map = {
            device["deviceId"]: device
            for device in raw_devices
        }

        device = device_map.get(device_id)

        if not device:
            return JSONResponse(
                status_code=404,
                content={
                    "success": False,
                    "error": "Device not found"
                }
            )

        info = device.get("deviceInfo", {})

        if info.get("deviceType") != "DEVICE_AIR_CONDITIONER":
            return JSONResponse(
                status_code=400,
                content={
                    "success": False,
                    "error": "Device is not an air conditioner"
                }
            )

        ac = await create_ac_device(api, device)

        # -------------------------------------------------
        # MODE
        # -------------------------------------------------

        if control == "mode":

            allowed_modes = [
                "COOL",
                "DRY",
                "FAN",
                "AUTO"
            ]

            if value not in allowed_modes:
                return JSONResponse(
                    status_code=400,
                    content={
                        "success": False,
                        "error": f"Invalid mode. Allowed: {allowed_modes}"
                    }
                )

            print(
                f"Setting MODE={value} "
                f"for {info.get('alias')}"
            )

            response = await ac.set_current_job_mode(value)

        # -------------------------------------------------
        # FAN SPEED
        # -------------------------------------------------

        elif control == "fan_speed":

            allowed_speeds = [
                "AUTO",
                "LOW",
                "MEDIUM",
                "HIGH"
            ]

            if value not in allowed_speeds:
                return JSONResponse(
                    status_code=400,
                    content={
                        "success": False,
                        "error": f"Invalid fan speed. Allowed: {allowed_speeds}"
                    }
                )

            print(
                f"Setting FAN={value} "
                f"for {info.get('alias')}"
            )

            response = await ac.set_wind_strength(value)

        return {
            "success": True,
            "device_id": device_id,
            "alias": info.get("alias", ""),
            "control": control,
            "value": value,
            "response": response
        }

    except Exception as e:

        traceback.print_exc()

        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": str(e)
            }
        )

    finally:

        await session.close()


# ---------------------------------------------------------
# SET AC TEMPERATURE
# ---------------------------------------------------------

@app.post("/api/devices/temperature")
async def set_temperature(request: Request):

    data = await request.json()

    device_id = data.get("device_id")
    temperature = data.get("temperature")

    if not device_id:
        return JSONResponse(
            status_code=400,
            content={
                "success": False,
                "error": "Device ID is required"
            }
        )

    if temperature is None:
        return JSONResponse(
            status_code=400,
            content={
                "success": False,
                "error": "Temperature is required"
            }
        )

    try:
        temperature = float(temperature)
    except (TypeError, ValueError):
        return JSONResponse(
            status_code=400,
            content={
                "success": False,
                "error": "Invalid temperature"
            }
        )

    # Common AC temperature range
    if temperature < 16 or temperature > 30:
        return JSONResponse(
            status_code=400,
            content={
                "success": False,
                "error": "Temperature must be between 16°C and 30°C"
            }
        )

    api, session = await create_thinq_api()

    try:

        raw_devices = await api.async_get_device_list()

        device_map = {
            device["deviceId"]: device
            for device in raw_devices
        }

        device = device_map.get(device_id)

        if not device:
            return JSONResponse(
                status_code=404,
                content={
                    "success": False,
                    "error": "Device not found"
                }
            )

        info = device.get("deviceInfo", {})

        if info.get("deviceType") != "DEVICE_AIR_CONDITIONER":
            return JSONResponse(
                status_code=400,
                content={
                    "success": False,
                    "error": "Device is not an air conditioner"
                }
            )

        ac = await create_ac_device(api, device)

        print(
            f"Setting temperature={temperature}°C "
            f"for {info.get('alias')}"
        )

        # Use COOL temperature control
        response = await ac.set_cool_target_temperature_c(
            temperature
        )

        return {
            "success": True,
            "device_id": device_id,
            "alias": info.get("alias", ""),
            "temperature": temperature,
            "response": response
        }

    except Exception as e:

        traceback.print_exc()

        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": str(e)
            }
        )

    finally:

        await session.close()

# ---------------------------------------------------------
# GET CURRENT AC STATUS
# ---------------------------------------------------------
# ---------------------------------------------------------
# GET CURRENT AC STATUS
# ---------------------------------------------------------

@app.get("/api/devices/status")
async def api_devices_status():

    api, session = await create_thinq_api()

    results = []

    try:

        raw_devices = await api.async_get_device_list()

        for device in raw_devices:

            device_id = device.get("deviceId")
            info = device.get("deviceInfo", {})

            alias = info.get(
                "alias",
                "Unnamed Device"
            )

            device_type = info.get(
                "deviceType",
                ""
            )

            # Only AC devices
            if device_type != "DEVICE_AIR_CONDITIONER":
                continue

            try:

                # -----------------------------------------
                # GET REAL STATUS FROM LG THINQ
                # -----------------------------------------

                status = await api.async_get_device_status(
                    device_id=device_id
                )

                # -----------------------------------------
                # EXTRACT ACTUAL VALUES
                # -----------------------------------------

                operation = status.get(
                    "operation",
                    {}
                )

                air_con_operation = operation.get(
                    "airConOperationMode"
                )

                job_mode = status.get(
                    "airConJobMode",
                    {}
                ).get(
                    "currentJobMode"
                )

                temperature = status.get(
                    "temperature",
                    {}
                )

                current_temperature = temperature.get(
                    "currentTemperature"
                )

                target_temperature = temperature.get(
                    "targetTemperature"
                )

                unit = temperature.get(
                    "unit",
                    "C"
                )

                air_flow = status.get(
                    "airFlow",
                    {}
                )

                wind_strength = air_flow.get(
                    "windStrength"
                )

                run_state = status.get(
                    "runState",
                    {}
                ).get(
                    "currentState"
                )

                # -----------------------------------------
                # DETERMINE POWER
                # -----------------------------------------

                power = (
                    "ON"
                    if air_con_operation == "POWER_ON"
                    else "OFF"
                    if air_con_operation == "POWER_OFF"
                    else "UNKNOWN"
                )

                print("\n================================")
                print("AC:", alias)
                print("Power:", power)
                print("Operation:", air_con_operation)
                print("Mode:", job_mode)
                print("Fan:", wind_strength)
                print(
                    "Current Temperature:",
                    current_temperature,
                    unit
                )
                print(
                    "Target Temperature:",
                    target_temperature,
                    unit
                )
                print("Run State:", run_state)
                print("================================\n")

                # -----------------------------------------
                # SEND CLEAN RESPONSE TO FRONTEND
                # -----------------------------------------

                results.append({

                    "device_id": device_id,

                    "alias": alias,

                    "model": info.get(
                        "modelName",
                        ""
                    ),

                    "success": True,

                    "power": power,

                    "operation": air_con_operation,

                    "mode": job_mode,

                    "fan_speed": wind_strength,

                    "current_temperature":
                        current_temperature,

                    "target_temperature":
                        target_temperature,

                    "temperature_unit": unit,

                    "run_state": run_state,

                    "raw_status": status
                })

            except Exception as e:

                traceback.print_exc()

                results.append({

                    "device_id": device_id,

                    "alias": alias,

                    "success": False,

                    "error": str(e)

                })

        return {

            "success": True,

            "devices": results

        }

    except Exception as e:

        traceback.print_exc()

        return JSONResponse(

            status_code=500,

            content={

                "success": False,

                "error": str(e)

            }

        )

    finally:

        await session.close()

    api, session = await create_thinq_api()

    results = []

    try:

        raw_devices = await api.async_get_device_list()

        print("\n\n========== RAW LG RESPONSE ==========\n")

        for device in raw_devices:

            print("RAW DEVICE:")
            print(device)

            # ---------------------------------------------
            # Extract device information
            # ---------------------------------------------

            device_id = device.get("deviceId")

            info = device.get("deviceInfo", {})

            alias = info.get(
                "alias",
                "Unnamed Device"
            )

            device_type = info.get(
                "deviceType",
                ""
            )

            print("\nAC:", alias)
            print("DEVICE ID:", device_id)

            # ---------------------------------------------
            # Only process AC
            # ---------------------------------------------

            if device_type != "DEVICE_AIR_CONDITIONER":

                print("Skipping non-AC device")

                continue

            # ---------------------------------------------
            # Validate device ID
            # ---------------------------------------------

            if not device_id:

                print("Missing device ID")

                continue

            try:

                # -----------------------------------------
                # GET REAL CURRENT STATUS
                # -----------------------------------------

                status = await api.async_get_device_status(
                    device_id=device_id
                )

                print("\nSTATUS:")
                print(status)

                results.append({
                    "device_id": device_id,
                    "alias": alias,
                    "model": info.get(
                        "modelName",
                        ""
                    ),
                    "success": True,
                    "status": status["operation"]["airConOperationMode"]
                })

            except Exception as e:

                traceback.print_exc()

                results.append({
                    "device_id": device_id,
                    "alias": alias,
                    "model": info.get(
                        "modelName",
                        ""
                    ),
                    "success": False,
                    "error": str(e)
                })

            print(
                "\n================================\n"
            )

        print(
            "\n========== END RESPONSE ==========\n"
        )

        return {
            "success": True,
            "devices": results
        }

    except Exception as e:
        traceback.print_exc()
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": str(e)
            }
        )
    finally:
        await session.close()
    api, session = await create_thinq_api()
    try:
        raw_devices = await api.async_get_device_list()
        print("\n\n========== RAW LG RESPONSE ==========\n")

        for device in raw_devices:
            print(device)
            print("AC OBJECT:")
            status = await api.async_get_device_status(device_id=device)

            print("\n================================")
            print(f"AC: {info.get('alias')}")
            print("DEVICE ID:", device_id)
            print("STATUS:", status)
            print("================================\n")
        print("\n========== END RESPONSE ==========\n")

        return {
            "success": True,
            "devices": raw_devices
        }

    except Exception as e:

        traceback.print_exc()

        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": str(e)
            }
        )

    finally:
        await session.close()