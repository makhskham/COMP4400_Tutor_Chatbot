## Heap order

A binary min-heap is a complete binary tree in which every parent's key is less than or equal to both of its children's keys. The ordering only applies between a parent and its own children; two keys sitting on different branches can be in any relative order at all. That is why a heap is not a sorted structure, and why finding an arbitrary key inside one takes linear time rather than logarithmic time.

## Array layout

Because a heap is always a complete binary tree, it can be stored in a plain array with no pointers at all. Using 1-based indices, the children of the node at index i live at indices 2i and 2i + 1, and the parent of index i lives at index i / 2 (integer division). The root is always at index 1, and the next open slot for a new key is always one past the current last element.

## Insertion

A new key is placed at the first open slot, which keeps the tree complete, and then it is sifted up: compare it with its parent, and if it is smaller, swap them and repeat with the new parent. The process stops as soon as the key is no longer smaller than its parent, or it reaches the root. This takes at most O(log n) swaps, since a complete tree of n nodes has height O(log n).

## Removing the minimum

The minimum is always the root. To remove it, the last element in the array is moved up to the root position, and the heap shrinks by one slot. That misplaced element is then sifted down: at each step it is swapped with the smaller of its two children, as long as it is larger than that child, until it settles into a position where the heap property holds again.
