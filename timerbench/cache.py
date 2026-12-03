"""Content-addressed reference-trace cache.

Key = sha256(canonical{assignment, program, reference version, protocol version}).
Every program is addressed by its own content, so two suites that share a *name* but differ in a
single program can never exchange outputs, and a reference/protocol version bump invalidates all
entries. Suite-level identity (for provenance) is suite_hash() over the ordered program list.
"""
from . import core


class RefCache:
    def __init__(self, ref_version=None, protocol_version=None, runner=None):
        self.ref_version = ref_version or core.REF_VERSION
        self.protocol_version = protocol_version or core.PROTOCOL_VERSION
        self.runner = runner or core.run_reference
        self._d = {}
        self.hits = self.misses = 0

    def key(self, z, program):
        return core.h({'z': {k: z[k] for k in core.FACTORS}, 'program': program,
                       'ref': self.ref_version, 'proto': self.protocol_version})

    def trace(self, z, program):
        k = self.key(z, program)
        if k in self._d:
            self.hits += 1
            stored_prog, tr = self._d[k]
            if stored_prog != core.canon(program):            # defence in depth: verify content
                raise RuntimeError('cache key collision')
            return tr
        self.misses += 1
        tr = self.runner(z, program)
        self._d[k] = (core.canon(program), tr)
        return tr

    def traces(self, z, programs):
        return [self.trace(z, p) for p in programs]


def suite_hash(programs):
    return core.h({'programs': programs, 'proto': core.PROTOCOL_VERSION})


DEFAULT = RefCache()
