"""Storage-only hooks for the registered Features interface; no training entry point.

The caller must supply previously registered, independently verified artifact IDs.
This module does not change model computation, origin lists or training settings.
"""
from contextlib import ExitStack
from pathlib import Path
import json
from cache import require

FAMILIES = ('Pretrained', 'Random_42', 'Random_123', 'Random_2026')

class LeaseStore:
    def __init__(self, catalog, keys):
        self.catalog = catalog
        self.keys = {str(Path(catalog.get(k)['path']).resolve()): k for k in keys}
        self.stack = ExitStack()
        self.closed = False
    def read_array(self, path, digest, mmap=False):
        require(not self.closed and mmap, 'Only active leased mmap reads supported')
        key = self.keys.get(str(Path(path).resolve()))
        require(key is not None, 'Unregistered feature path')
        require(self.catalog.get(key)['sha'] == digest, 'Receipt/catalog SHA mismatch')
        return self.stack.enter_context(self.catalog.array_reader(key))
    def close(self):
        if not self.closed:
            self.stack.close()
            self.closed = True

class RunnerFeatures:
    """Preserves native H/Q/origin lookup; adds leases until native mmap close."""
    def __init__(self, native_class, data, catalog, tag, index, keys):
        self.store = LeaseStore(catalog, keys)
        self.native = native_class(data, self.store, tag, index)
        self.closed = False
    def get(self, ids, arm):
        require(not self.closed, 'Read after family close')
        return self.native.get(ids, arm)
    def close(self):
        if not self.closed:
            try:
                self.native.close()
            finally:
                self.store.close()
                self.closed = True

class FamilyTurnover:
    def __init__(self, catalog):
        self.catalog = catalog
        self.active = None
    def open(self, native_class, data, tag, index, keys):
        require(tag in FAMILIES and self.active is None, 'Unknown/overlapping family')
        require(len(keys) == len(index['shards']), 'Incomplete shard map')
        for k, receipt in zip(keys, index['shards']):
            row = self.catalog.get(k)
            require(row['kind'] == 'feature' and row['state'] == 'REMOTE_VERIFIED', 'Verified restoration required')
            require(Path(row['path']).resolve() == Path(receipt['path']).resolve() and row['sha'] == receipt['sha256'], 'Shard receipt mismatch')
        self.catalog.guard.check()
        for k in keys:
            self.catalog.pin(k, True)
        feature = RunnerFeatures(native_class, data, self.catalog, tag, index, keys)
        self.active = (tag, tuple(keys), feature)
        return feature
    def finish(self, tag):
        require(self.active is not None and self.active[0] == tag, 'Wrong family boundary')
        _, keys, feature = self.active
        feature.close()
        # Check every shard before any eviction; retain active pins on failure.
        for k in keys:
            row = self.catalog.get(k)
            require(row['proof'] and json.loads(row['proof']).get('independent_cloud') is True, 'Cloud verification missing')
            require(self.catalog.db.execute('SELECT count(*) FROM readers WHERE object_id=?', (k,)).fetchone()[0] == 0, 'External reader blocks turnover')
        self.catalog.guard.check()
        for k in keys:
            self.catalog.pin(k, False)
            self.catalog.evict(k)
        self.active = None
        return {'family': tag, 'local_feature_shards_evicted': len(keys), 'independently_verified': True}


def require_resume_approval(record, explicit_approval=False):
    require(record.get('all_required_checks_passed') is True, 'Storage readiness incomplete')
    require(explicit_approval is True, 'Final user resume approval required')
