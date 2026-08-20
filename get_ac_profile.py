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

# PUT YOUR REAL BEDROOM 2 DEVICE ID HERE
DEVICE_ID = os.getenv('BEDROOM_DEVICE_ID')


async def main():

    if not PAT:
        raise RuntimeError("LG_THINQ_PAT is missing")

    session = ClientSession()

    try:

        api = ThinQApi(
            session=session,
            access_token=PAT,
            country_code=COUNTRY,
            client_id=str(uuid.uuid4()),
        )

        print("=" * 60)
        print("LG AC PROFILE")
        print("=" * 60)

        profile = await api.async_get_device_profile(
            device_id=DEVICE_ID
        )

        print(
            json.dumps(
                profile,
                indent=2,
                ensure_ascii=False
            )
        )

    finally:
        await session.close()


if __name__ == "__main__":
    asyncio.run(main())
