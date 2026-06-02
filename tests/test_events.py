import asyncio

from logdrain.events import Broadcaster, Event


async def test_broadcaster_delivers_to_a_subscriber():
    bus = Broadcaster()
    stream = bus.subscribe()
    pending = asyncio.ensure_future(stream.__anext__())
    await asyncio.sleep(0.05)  # let the subscriber register its queue

    await bus.publish(Event("new_template", {"cluster_id": 1}))
    event = await asyncio.wait_for(pending, timeout=2)

    assert event.type == "new_template"
    assert event.data["cluster_id"] == 1
    await stream.aclose()
