import threading
import time
import socket
import logging
import ast
from pymodbus.datastore import (
    ModbusSequentialDataBlock,
    ModbusSlaveContext,
    ModbusServerContext,
)
from pymodbus.server.sync import ModbusTcpServer
from pymodbus.client.sync import ModbusTcpClient

# ✅ Global variable to share datastore context between threads
GLOBAL_CONTEXT = None

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)


class ModbusLibrary:
    """Robot Framework library for Modbus Server & Client testing."""

    def __init__(self, host="127.0.0.1", port=5020, slave_id=1, *args, **kwargs):
        print("🚀 Initializing ModbusLibrary instance")
        try:
            self.host = str(host)
            self.port = int(port)
        except ValueError:
            self.host = "127.0.0.1"
            self.port = 5020
        self.slave = int(slave_id)
        self._server = None
        self._server_thread = None
        self._slave_context = None
        self._context = None
        self._client = None

    # ------------------------------------------------------------------
    # Utility: Ensure server port is open
    # ------------------------------------------------------------------
    def _wait_for_server_ready(self, timeout=5):
        """Wait until the Modbus server port is open before connecting."""
        start = time.time()
        while time.time() - start < timeout:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(0.5)
                try:
                    s.connect((self.host, self.port))
                    log.info(f"✅ Server is reachable at {self.host}:{self.port}")
                    return True
                except (ConnectionRefusedError, socket.timeout):
                    time.sleep(0.3)
        raise AssertionError(f"❌ Server not ready after {timeout}s on {self.host}:{self.port}")

    # ------------------------------------------------------------------
    # Utility: Ensure client connection
    # ------------------------------------------------------------------
    def _ensure_client(self):
        """Ensure Modbus client is connected (auto-reconnect if needed)."""
        if self._client is None:
            self._client = ModbusTcpClient(self.host, port=self.port)
        if not self._client.connect():
            log.warning(f"🔁 Reconnecting Modbus client to {self.host}:{self.port}")
            self._client = ModbusTcpClient(self.host, port=self.port)
            if not self._client.connect():
                raise AssertionError(f"❌ Cannot connect to Modbus server {self.host}:{self.port}")
        return self._client

    # ------------------------------------------------------------------
    # SERVER CONTROL
    # ------------------------------------------------------------------
    def start_server(self, host=None, port=None, size=100):
        """Start Modbus TCP server in background thread and wait until ready."""
        global GLOBAL_CONTEXT

        host = host or self.host
        port = int(port or self.port)

        # ✅ Initialize datastore synchronously
        store = ModbusSlaveContext(
            di=ModbusSequentialDataBlock(0, [False] * size),
            co=ModbusSequentialDataBlock(0, [False] * size),
            hr=ModbusSequentialDataBlock(0, [0] * size),
            ir=ModbusSequentialDataBlock(0, [0] * size),
        )

        # ✅ Global shared context for all threads
        context = ModbusServerContext(slaves={self.slave: store}, single=False)
        self._slave_context = store
        self._context = context
        GLOBAL_CONTEXT = store  # share context globally

        log.info("✅ Slave context initialized for coils, discrete, holding, and input registers.")

        # ✅ Start the server in a background thread
        def _serve():
            try:
                server = ModbusTcpServer(context, address=(host, port))
                self._server = server
                log.info(f"✅ Starting Modbus server on {host}:{port}")
                server.serve_forever()
            except Exception as e:
                log.error(f"❌ Server start failed: {e}")

        self._server_thread = threading.Thread(target=_serve, daemon=True)
        self._server_thread.start()

        # ✅ Wait until the port is open
        self._wait_for_server_ready(timeout=10)

        # ✅ Wait for global context to exist
        start = time.time()
        while (GLOBAL_CONTEXT is None) and (time.time() - start < 10):
            log.warning("⚠️ Waiting for global context...")
            time.sleep(0.5)

        if GLOBAL_CONTEXT is None:
            raise AssertionError("❌ Global context not initialized after startup delay")

        log.info("✅ Modbus server started and global context confirmed ready.")

    def stop_server(self):
        """Stop Modbus server gracefully."""
        if self._server:
            try:
                log.info("🛑 Stopping Modbus server...")
                self._server.shutdown()
                self._server.server_close()
                log.info("✅ Server stopped.")
            except Exception as e:
                log.error(f"Error stopping server: {e}")
        self._server = None

    def start_server_and_connect_client(self):
        """Suite setup: ensure server is running and client connected."""
        self.start_server()
        ok = self.connect_to_modbus()
        if not ok:
            raise AssertionError("Client failed to connect to server.")
        log.info("✅ Server and client ready for tests.")

    # ------------------------------------------------------------------
    # CLIENT CONTROL
    # ------------------------------------------------------------------
    def connect_to_modbus(self, host=None, port=None):
        host = host or self.host
        port = int(port or self.port)
        self._wait_for_server_ready()
        self._client = ModbusTcpClient(host, port=port)
        ok = self._client.connect()
        log.info(f"Client connected to {host}:{port} → {ok}")
        return ok

    def close_modbus_connection(self):
        if self._client:
            try:
                self._client.close()
                log.info("Client connection closed.")
            except Exception as e:
                log.error(f"Close error: {e}")
        self._client = None

    # ------------------------------------------------------------------
    # COILS / DISCRETE INPUTS
    # ------------------------------------------------------------------
    def read_coils(self, address, count=1, unit=None):
        unit = unit or self.slave
        client = self._ensure_client()
        rr = client.read_coils(int(address), int(count), unit=int(unit))
        if rr.isError():
            raise AssertionError(rr)
        return list(rr.bits)

    def write_coil(self, address, value, unit=None):
        unit = unit or self.slave
        client = self._ensure_client()
        rr = client.write_coil(int(address), bool(value), unit=int(unit))
        if rr.isError():
            raise AssertionError(rr)
        return True

    def read_discrete_inputs(self, address, count=1, unit=None):
        unit = unit or self.slave
        client = self._ensure_client()
        rr = client.read_discrete_inputs(int(address), int(count), unit=int(unit))
        if rr.isError():
            raise AssertionError(rr)
        return list(rr.bits)

    # ------------------------------------------------------------------
    # HOLDING / INPUT REGISTERS
    # ------------------------------------------------------------------
    def write_holding_registers(self, address, values, unit=None):
        unit = unit or self.slave
        client = self._ensure_client()
        if isinstance(values, str):
            try:
                values = ast.literal_eval(values)
            except Exception:
                values = [int(x) for x in values.strip("[]").split(",")]
        if isinstance(values, (int, float)):
            values = [int(values)]

        if len(values) == 1:
            rr = client.write_register(int(address), int(values[0]), unit=int(unit))
        else:
            rr = client.write_registers(int(address), list(map(int, values)), unit=int(unit))
        if rr.isError():
            raise AssertionError(rr)
        return True

    def read_holding_registers(self, address, count=1, unit=None):
        unit = unit or self.slave
        client = self._ensure_client()
        rr = client.read_holding_registers(int(address), int(count), unit=int(unit))
        if rr.isError():
            raise AssertionError(rr)
        return list(rr.registers)

    def read_input_registers(self, address, count=1, unit=None):
        unit = unit or self.slave
        client = self._ensure_client()
        rr = client.read_input_registers(int(address), int(count), unit=int(unit))
        if rr.isError():
            raise AssertionError(rr)
        return list(rr.registers)

    # ------------------------------------------------------------------
    # SERVER DATASTORE ACCESS
    # ------------------------------------------------------------------
    def set_server_values(self, table, address, values):
        """Directly modify server datastore."""
        global GLOBAL_CONTEXT

        # ✅ Retry if context not ready yet
        retries = 10
        while (self._slave_context is None and GLOBAL_CONTEXT is None) and retries > 0:
            log.warning("⚠️ Waiting for server context to initialize...")
            time.sleep(0.5)
            retries -= 1

        context = self._slave_context or GLOBAL_CONTEXT
        if context is None:
            raise AssertionError("Server context not initialized yet.")

        fc_map = {
            "coils": 1,
            "discrete_inputs": 2,
            "holding_registers": 3,
            "input_registers": 4,
        }

        if table not in fc_map:
            raise ValueError(f"Invalid table: {table}")

        if isinstance(values, str):
            try:
                values = ast.literal_eval(values)
            except Exception:
                values = [int(x) for x in values.strip("[]").split(",")]

        if isinstance(values, (int, float)):
            values = [int(values)]

        fc = fc_map[table]
        context.setValues(fc, int(address), list(map(int, values)))
        log.info(f"✅ Server {table} updated at {address} → {values}")
        return True
