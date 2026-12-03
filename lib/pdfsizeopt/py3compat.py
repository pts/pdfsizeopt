"""Helpers to keep processing binary data as str on Python 3.

Binary data is represented as a str of Latin-1 characters, i.e. each character
is a single byte. Conversion from and to bytes happens only here.
"""

import binascii
import builtins
import re as _re
import struct as _struct
import subprocess
import zlib as _zlib


def ToBytes(data):
  return data.encode('latin-1') if isinstance(data, str) else bytes(data)


def ToStr(data):
  return bytes(data).decode('latin-1')


def buffer(data, offset=0, size=None):
  return data[offset:] if size is None else data[offset : offset + size]


def HexEncode(data):
  return ToStr(binascii.hexlify(ToBytes(data)))


def HexDecode(data):
  try:
    return ToStr(binascii.unhexlify(ToBytes(data)))
  except binascii.Error as e:
    raise TypeError(str(e))  # Same as in Python 2.


class _Py2Key(object):
  """Sort key with the ordering of Python 2 for values of different types.

  None is the smallest, then numbers, then everything else by type name.
  """
  __slots__ = ['v']

  def __init__(self, v):
    self.v = v

  def __lt__(self, other):
    return _Py2Cmp(self.v, other.v) < 0


def _Py2Cmp(a, b):
  if type(a) is type(b) and isinstance(a, (list, tuple)):
    for x, y in zip(a, b):
      c = _Py2Cmp(x, y)
      if c:
        return c
    return (len(a) > len(b)) - (len(a) < len(b))
  def Rank(v):
    if v is None:
      return (0, '')
    if isinstance(v, (int, float)):
      return (1, '')
    return (2, type(v).__name__)
  ra, rb = Rank(a), Rank(b)
  if ra != rb:
    return (ra > rb) - (ra < rb)
  try:
    return (a > b) - (a < b)
  except TypeError:  # E.g. dict or object: keep the original order.
    return 0


def sorted(items):
  return builtins.sorted(items, key=_Py2Key)


class _BinaryFile(object):
  """Wraps a binary file, with Latin-1 str in read and write."""

  def __init__(self, f, process=None):
    self._f = f
    self._process = process

  def read(self, *args):
    return ToStr(self._f.read(*args))

  def readline(self, *args):
    return ToStr(self._f.readline(*args))

  def write(self, data):
    self._f.write(ToBytes(data))

  def close(self):
    """Returns the same value as os.popen(...).close() for processes."""
    self._f.close()
    if self._process is None:
      return None
    status = self._process.wait()
    if status < 0:
      return -status
    return (status << 8) or None

  def __getattr__(self, name):
    return getattr(self._f, name)

  def __enter__(self):
    return self

  def __exit__(self, *unused_args):
    self.close()


def open(file_name, mode='r'):
  assert 'b' in mode, mode
  return _BinaryFile(builtins.open(file_name, mode))


def popen(cmd, mode='rb'):
  assert mode == 'rb', mode
  p = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE)
  return _BinaryFile(p.stdout, p)


class struct(object):
  error = _struct.error
  calcsize = staticmethod(_struct.calcsize)

  @staticmethod
  def pack(fmt, *args):
    return ToStr(_struct.pack(
        fmt, *[ToBytes(a) if isinstance(a, str) else a for a in args]))

  @staticmethod
  def unpack(fmt, data):
    return tuple(ToStr(v) if isinstance(v, bytes) else v
                 for v in _struct.unpack(fmt, ToBytes(data)))


class _Decompressor(object):
  def __init__(self, *args):
    self._zd = _zlib.decompressobj(*args)

  def decompress(self, data, *args):
    return ToStr(self._zd.decompress(ToBytes(data), *args))

  def flush(self):
    return ToStr(self._zd.flush())

  @property
  def unused_data(self):
    return ToStr(self._zd.unused_data)

  @property
  def unconsumed_tail(self):
    return ToStr(self._zd.unconsumed_tail)


class zlib(object):
  error = _zlib.error
  decompressobj = _Decompressor

  @staticmethod
  def compress(data, level=-1):
    return ToStr(_zlib.compress(ToBytes(data), level))

  @staticmethod
  def decompress(data, *args):
    return ToStr(_zlib.decompress(ToBytes(data), *args))

  @staticmethod
  def adler32(data, *args):
    return _zlib.adler32(ToBytes(data), *args)

  @staticmethod
  def crc32(data, *args):
    return _zlib.crc32(ToBytes(data), *args)


_INLINE_FLAGS_RE = _re.compile(r'(?<!\\)\(\?([imsx]+)\)')


def _Re(pattern, flags):
  """Moves inline flags to flags: Python 3 allows them only at the start."""
  if not isinstance(pattern, str):
    return pattern, flags
  for match in _INLINE_FLAGS_RE.finditer(pattern):
    for c in match.group(1):
      flags |= getattr(_re, c.upper())
  return _INLINE_FLAGS_RE.sub('', pattern), flags | _re.ASCII


class re(object):
  """Like the re module, but \\s, \\d, \\w and \\b match only ASCII."""
  escape = staticmethod(_re.escape)
  error = _re.error
  DOTALL = S = _re.DOTALL
  MULTILINE = M = _re.MULTILINE
  IGNORECASE = I = _re.IGNORECASE
  VERBOSE = X = _re.VERBOSE

  @staticmethod
  def compile(pattern, flags=0):
    return _re.compile(*_Re(pattern, flags))

  @staticmethod
  def match(pattern, data, flags=0):
    return re.compile(pattern, flags).match(data)

  @staticmethod
  def search(pattern, data, flags=0):
    return re.compile(pattern, flags).search(data)

  @staticmethod
  def sub(pattern, repl, data, count=0, flags=0):
    return re.compile(pattern, flags).sub(repl, data, count=count)

  @staticmethod
  def split(pattern, data, maxsplit=0, flags=0):
    return re.compile(pattern, flags).split(data, maxsplit=maxsplit)

  @staticmethod
  def findall(pattern, data, flags=0):
    return re.compile(pattern, flags).findall(data)

  @staticmethod
  def finditer(pattern, data, flags=0):
    return re.compile(pattern, flags).finditer(data)
