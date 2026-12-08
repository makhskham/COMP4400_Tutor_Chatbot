## Load factor

The load factor of a hash table is alpha = n / m, where n is the number of stored keys and m is the number of slots. It is the single number that predicts how expensive an operation will be: as alpha climbs toward 1, both insertion and lookup slow down, because more keys are competing for the same slots and collisions pile up. A table is considered crowded once alpha passes roughly 0.7, well before it is technically full.

## Resizing

When the load factor crosses a chosen threshold, the table allocates a new array, usually double the old size, and reinserts every existing key into it. This reinsertion is required because a key's slot is computed from its hash modulo the table size, so every key's slot changes the moment the size changes. A single insertion that triggers a resize costs O(n), since it touches every key, but because resizes become exponentially rarer as the table grows, the average cost of an insertion over many operations is still O(1). This is called amortized constant time.

## Collision resolution: chaining

With chaining, each slot holds a small list (or another structure) of every key that hashed to it. Insertion appends to the list at the right slot; lookup walks that list comparing keys. Chaining degrades gracefully: even a table with a high load factor still works correctly, it just has longer chains to walk. Its downside is the extra memory for the list pointers and the lack of cache locality when the chain is scattered across the heap.

## Collision resolution: open addressing and tombstones

With open addressing, every key lives directly in the array itself; a collision is resolved by probing forward (linear probing) or by a hash-derived sequence (quadratic probing, double hashing) until an empty slot is found. Deleting a key is the tricky part: simply clearing its slot would break the probe sequence for any later key that was pushed past it, making that key unreachable. The fix is a tombstone, a special marker that says "a key used to be here, keep probing past this slot during a search, but you may reuse it during an insertion."
