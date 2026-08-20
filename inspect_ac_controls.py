import asyncio
import inspect
import os
import uuid

from aiohttp import ClientSession
from dotenv import load_dotenv

from thinqconnect.thinq_api import ThinQApi
from thinqconnect import AirConditionerDevice


load_dotenv()

PAT = os.getenv("LG_THINQ_PAT")
COUNTRY = os.getenv("LG_THINQ_COUNTRY", "IN")
DEVICE_ID = os.getenv('BEDROOM_DEVICE_ID')

async def main():
    if not PAT:
        raise RuntimeError(
            "LG_THINQ_PAT is missing from .env"
        )

    if not DEVICE_ID:
        raise RuntimeError(
            "LG_THINQ_DEVICE_ID is missing from .env"
        )

    session = ClientSession()

    try:

        api = ThinQApi(
            session=session,
            access_token=PAT,
            country_code=COUNTRY,
            client_id=str(uuid.uuid4()),
        )

        profile = await api.async_get_device_profile(
            device_id=DEVICE_ID
        )

        device = AirConditionerDevice(
            thinq_api=api,
            device_id=DEVICE_ID,
            device_type="DEVICE_AIR_CONDITIONER",
            model_name="WIN_056905_WW",
            alias="Bedroom 2",
            reportable=True,
            profile=profile,
        )

        print("\n")
        print("=" * 60)
        print("AVAILABLE AC CONTROL METHODS")
        print("=" * 60)

        for name in dir(device):

            if name.startswith("_"):
                continue

            attribute = getattr(device, name)

            if callable(attribute):

                try:
                    signature = inspect.signature(attribute)

                    print(
                        f"{name}{signature}"
                    )

                except Exception:
                    pass

        print("\n")
        print("=" * 60)
        print("WRITABLE PROPERTIES")
        print("=" * 60)

        print(
            device.profiles.writable_properties
        )

    finally:

        await session.close()


if __name__ == "__main__":
    asyncio.run(main())