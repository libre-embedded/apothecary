# Process Tasks

## Intent

Individual tasks allow control over a command-line invocation: `stdout` and
`stderr` logging, `stdin` interaction via `send_stdin <payload>` command and
more.

## Discussion

* get status via
  [`/proc/<pid>/stat` and others](https://man7.org/linux/man-pages/man5/proc_pid_stat.5.html)
* configurable initial `kill_signal` (for shutdown as well?)
* implement `remind` command
* handling shutdown + signal propagation
    * needs to be workable with shutdown behaviors/requirements of production
      processes (what are these? i.e. Minecraft or other game servers)
