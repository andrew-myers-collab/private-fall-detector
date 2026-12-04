"""I2C accelerometer access. Set the constants from your sensor data sheet before use.

While any constant is None, code.py prints a CONFIG message and stays in fault (amber).
"""
I2C_ADDR = None    # 7-bit I2C address of the sensor
DATA_REG = None    # first output register (X low byte); add the auto-increment bit if the sensor needs it
LSB_PER_G = None   # counts per g at the range you select
INIT_WRITES = ()   # (register, value) pairs that wake the sensor and set 50 Hz and the range


def configured():
    return None not in (I2C_ADDR, DATA_REG, LSB_PER_G)


def _write(i2c, reg, value):
    while not i2c.try_lock():
        pass
    try:
        i2c.writeto(I2C_ADDR, bytes((reg, value)))
    finally:
        i2c.unlock()


def init(i2c):
    for reg, value in INIT_WRITES:
        _write(i2c, reg, value)


def read(i2c, buf=bytearray(6)):
    """Return (ax, ay, az) in g. Assumes little-endian signed 16-bit X, Y, Z."""
    while not i2c.try_lock():
        pass
    try:
        i2c.writeto_then_readfrom(I2C_ADDR, bytes((DATA_REG,)), buf)
    finally:
        i2c.unlock()
    out = []
    for i in (0, 2, 4):
        v = buf[i] | (buf[i + 1] << 8)
        if v >= 32768:
            v -= 65536
        out.append(v / LSB_PER_G)
    return out
