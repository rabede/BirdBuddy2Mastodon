import asyncio
import pprint

from birdbuddy.client import BirdBuddy

bb = BirdBuddy("ralf.bell@web.de", "buddyrabe1.")

# Using coroutines with async/await:
async def async_test():
    await bb.refresh()
    pprint.pprint(bb.feeders)

# Without async/await, including from a top-level module:
result = asyncio.run(bb.refresh())
pprint.pprint(result)
pprint.pprint(bb.feeders)