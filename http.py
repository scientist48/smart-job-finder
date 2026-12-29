import httpx
from ..config import TIMEOUT
async def get(url,params=None,headers=None):
    async with httpx.AsyncClient(timeout=TIMEOUT,follow_redirects=True) as c:
        x=await c.get(url,params=params,headers=headers);x.raise_for_status();return x.json()
async def post(url,payload):
    async with httpx.AsyncClient(timeout=TIMEOUT) as c:
        x=await c.post(url,json=payload);x.raise_for_status();return x.json()
