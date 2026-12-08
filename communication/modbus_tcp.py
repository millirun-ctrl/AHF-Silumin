"""Small, strict Modbus TCP client for the documented Sinexcel read/write requests.

The client deliberately permits one in-flight transaction per socket. This is
the compatibility-safe mode for Sinexcel firmware that rejects pipelined
requests. TCP socket options reduce small-packet latency and improve dead-peer
detection without changing Modbus request ordering or register semantics.
"""
from __future__ import annotations

import socket
import struct
import threading


class ModbusError(Exception):
    pass


class ModbusTCP:
    def __init__(self, host: str, port: int, unit_id: int, timeout: float):
        self.host, self.port, self.unit_id, self.timeout = host, port, unit_id, timeout
        self.sock: socket.socket | None = None
        self.transaction_id = 0
        self._interrupted = threading.Event()
        # A lock prevents accidental interleaving if a future caller invokes
        # this client from more than one thread. It does NOT pipeline requests.
        self._exchange_lock = threading.RLock()

    def _configure_socket(self, sock: socket.socket) -> None:
        """Apply low-latency, portable TCP options; unsupported options are skipped."""
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)

        # Keep-alive timings are best-effort and vary by OS. They only affect
        # detection of a dead peer, not the Modbus polling interval.
        for option_name, value in (
            ("TCP_KEEPIDLE", 15),
            ("TCP_KEEPINTVL", 5),
            ("TCP_KEEPCNT", 3),
        ):
            option = getattr(socket, option_name, None)
            if option is not None:
                try:
                    sock.setsockopt(socket.IPPROTO_TCP, option, value)
                except OSError:
                    pass

        # Keep the existing application timeout as the authoritative
        # request/response deadline.
        sock.settimeout(max(0.05, float(self.timeout)))

    def connect(self) -> None:
        with self._exchange_lock:
            if self._interrupted.is_set():
                raise ModbusError("Опрос остановлен")
            self.close()
            sock = socket.create_connection(
                (self.host, self.port), max(0.05, float(self.timeout))
            )
            try:
                self._configure_socket(sock)
            except Exception:
                sock.close()
                raise
            self.sock = sock
            if self._interrupted.is_set():
                self.close()
                raise ModbusError("Опрос остановлен")

    def close(self) -> None:
        with self._exchange_lock:
            sock, self.sock = self.sock, None
            if sock is not None:
                try:
                    sock.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
                try:
                    sock.close()
                except OSError:
                    pass

    def interrupt(self) -> None:
        """Wake a blocking read during orderly shutdown; the worker closes it."""
        self._interrupted.set()
        sock = self.sock
        if sock is not None:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    def _recv_exact(self, count: int) -> bytes:
        sock = self.sock
        if sock is None:
            raise ModbusError("Нет TCP-соединения")
        data = bytearray()
        while len(data) < count:
            part = sock.recv(count - len(data))
            if not part:
                raise ModbusError("Устройство закрыло TCP-соединение")
            data.extend(part)
        return bytes(data)

    def _exchange(self, function: int, pdu: bytes) -> bytes:
        # One request at a time per socket: this matches the behavior supported
        # by the current production worker and avoids unsafe response mixing.
        with self._exchange_lock:
            if self._interrupted.is_set():
                raise ModbusError("Опрос остановлен")
            sock = self.sock
            if sock is None:
                raise ModbusError("Нет TCP-соединения")
            self.transaction_id = (self.transaction_id + 1) & 0xFFFF
            transaction_id = self.transaction_id
            frame = (
                struct.pack(">HHHB", transaction_id, 0, len(pdu) + 1, self.unit_id)
                + pdu
            )
            sock.sendall(frame)
            header = self._recv_exact(7)
            tid, protocol, length, unit = struct.unpack(">HHHB", header)
            if tid != transaction_id or protocol != 0 or unit != self.unit_id:
                raise ModbusError(
                    "Некорректный заголовок Modbus TCP "
                    f"(TID={tid}, ожидается {transaction_id}; protocol={protocol}; unit={unit})"
                )
            if length < 2 or length > 254:
                raise ModbusError("Некорректная длина ответа Modbus TCP")
            pdu_reply = self._recv_exact(length - 1)
            if not pdu_reply:
                raise ModbusError("Пустой PDU ответа Modbus TCP")
            if pdu_reply[0] & 0x80:
                code = pdu_reply[1] if len(pdu_reply) > 1 else -1
                raise ModbusError(f"Исключение Modbus от устройства (код {code})")
            if pdu_reply[0] != function:
                raise ModbusError("Код функции ответа не совпадает с запросом")
            return pdu_reply[1:]

    def _request(self, function: int, address: int, quantity: int) -> bytes:
        if not 1 <= quantity <= (2000 if function == 2 else 125):
            raise ValueError("Количество элементов вне ограничений Modbus")
        if not 0 <= address <= 0xFFFF or address + quantity > 0x10000:
            raise ValueError("Адрес запроса выходит за диапазон Modbus")
        return self._exchange(function, struct.pack(">BHH", function, address, quantity))

    def read_discrete_inputs(self, address: int, quantity: int) -> list[bool]:
        reply = self._request(2, address, quantity)
        byte_count = (quantity + 7) // 8
        if not reply or reply[0] != byte_count or len(reply) != byte_count + 1:
            raise ModbusError("Некорректный ответ FC02")
        packed = reply[1:]
        return [bool(packed[i // 8] & (1 << (i % 8))) for i in range(quantity)]

    def read_input_registers(self, address: int, quantity: int) -> list[int]:
        reply = self._request(4, address, quantity)
        byte_count = quantity * 2
        if not reply or reply[0] != byte_count or len(reply) != byte_count + 1:
            raise ModbusError("Некорректный ответ FC04")
        return list(struct.unpack(f">{quantity}H", reply[1:]))

    def read_holding_registers(self, address: int, quantity: int) -> list[int]:
        reply = self._request(3, address, quantity)
        byte_count = quantity * 2
        if not reply or reply[0] != byte_count or len(reply) != byte_count + 1:
            raise ModbusError("Некорректный ответ FC03")
        return list(struct.unpack(f">{quantity}H", reply[1:]))

    def write_multiple_registers(self, address: int, values: list[int]) -> None:
        """Write registers using Modbus FC16 and validate the echoed address/count."""
        quantity = len(values)
        if not 1 <= quantity <= 123:
            raise ValueError("FC16 допускает от 1 до 123 регистров")
        if not 0 <= address <= 0xFFFF or address + quantity > 0x10000:
            raise ValueError("Адрес FC16 выходит за диапазон Modbus")
        if any(not isinstance(value, int) or not 0 <= value <= 0xFFFF for value in values):
            raise ValueError("Значение регистра должно быть целым числом 0–65535")
        payload = struct.pack(f">{quantity}H", *values)
        pdu = struct.pack(">BHHB", 16, address, quantity, len(payload)) + payload
        reply = self._exchange(16, pdu)
        if len(reply) != 4:
            raise ModbusError("Некорректный ответ FC16")
        echoed_address, echoed_quantity = struct.unpack(">HH", reply)
        if echoed_address != address or echoed_quantity != quantity:
            raise ModbusError("Ответ FC16 подтвердил другой адрес или количество регистров")
