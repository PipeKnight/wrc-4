# WRC 4 Recomp 0.1.1

In preparation, not released. Changes since [0.1.0](RELEASE-0.1.0.md):

- The drawing thread takes many short triangle strips together. The picture stays the same.

## Speed

Measured at the start of a stage on an idle machine with efficiency cores of an i5-13500 and a strong graphics card. The game needs 50 pictures a second. Average, and the
slowest 5 % in brackets:

| Resolution | 2 cores | 4 cores | 8 cores |
| --- | --- | --- | --- |
| 1x | 59 (42) | 88 (76) | 88 (77) |
| 2x | 46 (35) | 59 (52) | 58 (52) |
| 3x | 39 (31) | 44 (41) | 44 (41) |
| 4x | 35 (29) | 37 (34) | 37 (35) |

On eight of these cores the new way of drawing brings 83 to 88 pictures a second at 1x, and 50 to 58 at 2x.

**Still too slow:** 3x and 4x on such cores, and two cores at every resolution when much is on the screen.
