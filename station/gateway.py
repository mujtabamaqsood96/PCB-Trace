"""Read-only OPC UA mirror of the local SQLite history. No PLC connection."""
import argparse
import asyncio
import json
from pathlib import Path
from asyncua import Client, Server, ua
from .history import DB, snapshot

ENDPOINT='opc.tcp://127.0.0.1:48418/trace/'
NAMESPACE='urn:pcb:trace:1'


def latest(path):
    s=snapshot(path)
    r=s['runs'][0]
    return {k:r[k] for k in ('run','scenario','job','state','alarm','frame','passed','reviewed','strokes')}


async def gateway(path=DB,ready=None):
    server=Server()
    await server.init()
    server.set_endpoint(ENDPOINT)
    server.set_security_policy([ua.SecurityPolicyType.NoSecurity])
    server.set_identity_tokens([ua.AnonymousIdentityToken])
    ns=await server.register_namespace(NAMESPACE)
    cell=await server.nodes.objects.add_object_with_id(ua.NodeId('Cell',ns),ua.QualifiedName('Cell',ns))
    values=latest(path)
    nodes={}
    for key,value in values.items():
        node=await cell.add_variable_with_id(ua.NodeId('Cell.'+key,ns),ua.QualifiedName(key,ns),ua.Variant.from_python(value))
        await node.set_read_only()
        nodes[key]=node
    async with server:
        if ready:ready.set()
        while True:
            current=latest(path)
            for k,v in current.items():
                if values[k]!=v:
                    await nodes[k].write_value(v)
            values=current
            await asyncio.sleep(.25)


async def verify(path=DB):
    event=asyncio.Event()
    task=asyncio.create_task(gateway(path,event))
    try:
        ready=asyncio.create_task(event.wait())
        done,_=await asyncio.wait([task,ready],timeout=30,return_when=asyncio.FIRST_COMPLETED)
        if task in done:await task
        if not ready.done():raise TimeoutError('OPC UA startup')
        async with Client(ENDPOINT) as client:
            ns=await client.get_namespace_index(NAMESPACE)
            expected=latest(path)
            nodes={k:client.get_node(ua.NodeId('Cell.'+k,ns)) for k in expected}
            result={k:await n.read_value() for k,n in nodes.items()}
            if result!=expected:raise ValueError('Mismatch')
            try:
                await nodes['passed'].write_value(999)
            except (ua.UaStatusCodeError,) as ex:
                if ex.code not in (ua.StatusCodes.BadUserAccessDenied,ua.StatusCodes.BadNotWritable):raise
                result['write_test']=ua.StatusCode(ex.code).name
            else:raise ValueError('Write succeeded')
            if await nodes['passed'].read_value()!=expected['passed']:raise ValueError('Counter changed')
            return result
    finally:
        task.cancel()
        try:await task
        except asyncio.CancelledError:pass


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--db',type=Path,default=DB)
    args=parser.parse_args()
    if args.check:print(json.dumps(asyncio.run(verify(args.db)),indent=2))
    else:asyncio.run(gateway(args.db))


