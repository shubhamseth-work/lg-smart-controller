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


async def main():

    if not PAT:
        raise RuntimeError(
            "LG_THINQ_PAT is missing. Check your .env file."
        )

    client_id = str(uuid.uuid4())

    print("=" * 50)
    print("LG ThinQ Device Discovery")
    print("=" * 50)
    print()
    print("Country:", COUNTRY)
    print("Client ID:", client_id)
    print()
    print("Connecting to LG ThinQ...")
    print()

    async with ClientSession() as session:

        api = ThinQApi(
            session=session,
            access_token=PAT,
            country_code=COUNTRY,
            client_id=client_id,
        )

        print("Requesting device list...")

        devices = await api.async_get_device_list()

        print()
        print("LG ThinQ Devices:")
        print("-" * 50)

        print(json.dumps(
            devices,
            indent=2,
            ensure_ascii=False
        ))


if __name__ == "__main__":
    asyncio.run(main())
