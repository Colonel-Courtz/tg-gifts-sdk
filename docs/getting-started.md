# Getting Started

Install locally:

```bash
python -m pip install -e .
```

Use the unified client:

```python
import asyncio
from tg_gifts_sdk import UnifiedClient

async def main() -> None:
    async with UnifiedClient() as client:
        floors = await client.get_floor_stats("Plush Pepe")
        for venue, stats in floors.items():
            print(venue, stats.floor_price_ton)

asyncio.run(main())
```

For production use, pass confirmed endpoint paths through `MarketplaceEndpoints` or contribute verified per-venue defaults.
