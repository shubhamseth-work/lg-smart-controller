import asyncio
import json
import os
import uuid

from aiohttp import ClientSession
from dotenv import load_dotenv
from thinqconnect.thinq_api import ThinQApi


load_dotenv()

PAT = os.getenv("LG_THINQ_PAT")
COUNTRY = os.getenv("LG_THINQ_COUNTRY", "IN")

DEVICE_ID = os.getenv('BEDROOM_DEVICE_ID')
print('OS', os.getenv('BEDROOM_DEVICE_ID'))
DEVICE_ID = "24aa26afea148a55b12e188aeb21b4e30563a21e9e066f62094c43a209ba49e3"


async def main():

    if not PAT:
        raise RuntimeError("LG_THINQ_PAT is missing")

    if not DEVICE_ID:
        raise RuntimeError("DEVICE_ID is missing")

    client_id = str(uuid.uuid4())

    async with ClientSession() as session:

        api = ThinQApi(
            session=session,
            access_token=PAT,
            country_code=COUNTRY,
            client_id=client_id,
        )

        print("=" * 60)
        print("LG THINQ AC INSPECTION")
        print("=" * 60)

        print("\nDevice ID:")
        print(DEVICE_ID)

        # ---------------------------------
        # DEVICE PROFILE
        # ---------------------------------

        print("\n\n========== DEVICE PROFILE ==========\n")

        profile = await api.async_get_device_profile(
            DEVICE_ID
        )

        print(
            json.dumps(
                profile,
                indent=2,
                ensure_ascii=False
            )
        )

        # ---------------------------------
        # DEVICE STATE
        # ---------------------------------

        print("\n\n========== DEVICE STATE ==========\n")

        state = await api.async_get_device_status(
            DEVICE_ID
        )

        print(
            json.dumps(
                state,
                indent=2,
                ensure_ascii=False
            )
        )


if __name__ == "__main__":
    asyncio.run(main())