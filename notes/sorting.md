## Comparison sorts and their lower bound

Any sorting algorithm that decides the order of elements purely by comparing pairs of them needs at least O(n log n) comparisons in the worst case; this is a hard limit that comes from counting how many possible orderings of n elements there are, not from any particular algorithm's cleverness. Merge sort and heapsort both reach this bound. Insertion sort and selection sort do not, running in O(n^2), which is fine for small or nearly-sorted inputs but far too slow for large random ones.

## Quicksort's partition step

Quicksort picks a pivot element and rearranges the array so that everything smaller than the pivot ends up to its left and everything larger ends up to its right, with the pivot itself landing in its final sorted position. It then recurses separately on the left and right sections. The partition step itself is O(n), and because each recursive call works on a strictly smaller piece, the whole sort averages O(n log n), though a consistently bad pivot choice (such as always picking the first element of an already-sorted array) degrades it to O(n^2).

## Stability

A sort is stable if two elements that compare as equal keep their original relative order in the output. This matters whenever a sort is used as a building block: sorting a list of students by grade and then, separately, by last name only produces a sensible combined ordering (alphabetical within each grade) if the second sort is stable, so that the first sort's work is not scrambled. Merge sort and insertion sort are naturally stable; a plain implementation of quicksort and heapsort are not.

## Choosing a sort by its constraints

In practice the right sort depends on more than just the comparison count: merge sort needs O(n) extra memory for merging, while quicksort and heapsort can sort in place; insertion sort, despite its O(n^2) worst case, is often the fastest in practice on very small arrays or arrays that are already almost sorted, which is why many library sort implementations switch to it below some small size threshold.
