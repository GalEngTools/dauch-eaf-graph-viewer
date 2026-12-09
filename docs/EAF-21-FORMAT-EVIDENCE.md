# EAF-21 Reporter summary format evidence

Tracked in [issue #35](https://github.com/GalEngTools/dauch-eaf-graph-viewer/issues/35).

The local AMI GE International Reporter help describes daily summaries with one row per heat and monthly summaries with one row per day. It describes averaging, and the report configuration help says the calculation is configurable. The bundled Reporter executable identifies itself as 3.01.18 Alfa. This identifies the reference application, but the installed producer version and a fresh export have yet to be verified.

| Summary | Evidence | Still needed |
| --- | --- | --- |
| Daily | The data-log help says .rdp. The configuration help says rpd and the executable lists *.rpd for daily files. | Confirm the extension emitted by Create Report Files with heat logs as input. Obtain an unmodified representative export or a vendor format specification. |
| Monthly | The help and executable both identify .rpm. Reporter describes generating this summary from daily inputs. | Obtain an unmodified representative export or a vendor format specification. |

Record the exporting application and exact version, export settings, and expected row timestamps, channel names and values for each sample. The four previously checked recordings were VisualKB RPH. The reference archive did not contain either summary format. Reader work remains open for both formats. Keep the reference archive and plant exports local. Use generated fixtures for repository tests once the formats are established.
