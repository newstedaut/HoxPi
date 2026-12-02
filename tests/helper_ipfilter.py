"""Hilfsprozess fuer test_integration: Modbus-Server mit --allow-ip, ein Leseversuch von 127.0.0.1.
Eigener Prozess, weil der Filter die pymodbus-Klasse fuer den ganzen Prozess aendert.
Aufruf: helper_ipfilter.py <registers.json> <erlaubte Netze>   ->  gibt ACCEPTED oder REJECTED aus."""
import os, socket, struct, sys, threading, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "bridge"))
import hoval_bridge as hb

regs, allow = sys.argv[1], sys.argv[2]
ctx, block = hb.build_modbus(hb.RegMap(regs), lambda a, v: set())
block.set_internal(1497, [500])
hb.install_modbus_ip_filter(allow)
s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
from pymodbus.server import StartTcpServer
threading.Thread(target=lambda: StartTcpServer(context=ctx, address=("127.0.0.1", port)), daemon=True).start()
out = "NO SERVER"
for _ in range(100):
    try:
        with socket.create_connection(("127.0.0.1", port), 2) as c:
            c.settimeout(2)
            c.sendall(struct.pack(">HHHBBHH", 7, 0, 6, 1, 3, 1497, 1))
            try:
                r = c.recv(260)
            except (ConnectionError, socket.timeout):
                r = b""
        out = "ACCEPTED" if r[9:11] == b"\x01\xf4" else "REJECTED"
        break
    except OSError:
        time.sleep(0.05)
print(out)
