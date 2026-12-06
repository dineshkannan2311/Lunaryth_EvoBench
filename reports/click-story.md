# EvoBench: the click story

```mermaid
%% The EvoBench story of pallets/click @ 08b803cf32ce (generated from saved facts, no AI).
flowchart LR
  public_entry["<b>Public Entry Point</b><br/>📋 1 features found<br/>🧪 100% run by click tests"]:::good
  core_framework["<b>Core Command Framework</b><br/>📋 401 features found<br/>🧪 92% run by click tests<br/>🔍 2 new-feature gap(s)"]:::good
  parameter_types["<b>Parameter Types and Conversion</b><br/>📋 59 features found<br/>🧪 89% run by click tests<br/>🔍 1 new-feature gap(s)"]:::mid
  parsing["<b>Command Line Parsing</b><br/>📋 2 features found<br/>🧪 98% run by click tests"]:::good
  terminal_ui["<b>Terminal User Interface</b><br/>📋 101 features found<br/>🧪 66% run by click tests<br/>🔍 1 new-feature gap(s)"]:::low
  utilities["<b>Cross Platform Utilities</b><br/>📋 39 features found<br/>🧪 69% run by click tests<br/>🔍 1 new-feature gap(s)"]:::low
  shell_completion["<b>Shell Completion Support</b><br/>📋 14 features found<br/>🧪 88% run by click tests"]:::mid
  testing_support["<b>Testing Utilities</b><br/>📋 63 features found<br/>🧪 86% run by click tests<br/>🔍 1 new-feature gap(s)"]:::mid
  core_framework --> parameter_types
  core_framework --> parsing
  core_framework -.-> shell_completion
  core_framework --> terminal_ui
  core_framework --> testing_support
  core_framework --> utilities
  parameter_types -.-> shell_completion
  parameter_types --> testing_support
  parameter_types --> utilities
  parsing --> core_framework
  parsing -.-> shell_completion
  parsing --> testing_support
  public_entry --> core_framework
  public_entry --> parameter_types
  public_entry -.-> parsing
  public_entry --> terminal_ui
  public_entry --> testing_support
  public_entry --> utilities
  shell_completion --> core_framework
  shell_completion --> utilities
  terminal_ui --> core_framework
  terminal_ui --> parameter_types
  terminal_ui --> testing_support
  terminal_ui --> utilities
  testing_support --> core_framework
  testing_support --> terminal_ui
  testing_support --> utilities
  utilities --> core_framework
  utilities --> parsing
  utilities -.-> testing_support
  general["<b>Whole library</b><br/>📋 80 features about click as a whole<br/>(total: 760 clear features)"]:::note
  t1(["<b>TASK: Assert that a prompt was shown, in CliRunner results</b><br/>✅ strong, packed"]):::done
  t1 ==>|adds a feature to| testing_support
  t2(["<b>TASK: Global Default Map Configuration</b><br/>⏸ not built: only partly new (click has default_map)"]):::parked
  t2 ==>|adds a feature to| core_framework
  t3(["<b>TASK: IP address parameter type</b><br/>✅ strong, packed"]):::done
  t3 ==>|adds a feature to| parameter_types
  t4(["<b>TASK: Mutually exclusive options</b><br/>❌ parked: the alternative key broke 939 old tests"]):::parked
  t4 ==>|adds a feature to| core_framework
  t5(["<b>TASK: Secret options for sensitive values</b><br/>❌ parked: no working answer key"]):::parked
  t5 ==>|adds a feature to| core_framework
  t6(["<b>TASK: Secure File Path Validation</b><br/>🔄 in repair: the 2 keys agree on 14 of 28 probes"]):::work
  t6 ==>|adds a feature to| parameter_types
  t7(["<b>TASK: Selection menu for the terminal</b><br/>✅ strong, packed"]):::done
  t7 ==>|adds a feature to| terminal_ui
  t8(["<b>TASK: Structured Help Output for Groups</b><br/>✅ strong, packed"]):::done
  t8 ==>|adds a feature to| core_framework
  t9(["<b>TASK: Tamper-Proof Configuration File</b><br/>❌ parked: the DeepSeek developer made an empty change"]):::parked
  t9 ==>|adds a feature to| utilities
  t10(["<b>TASK: True color detection utility</b><br/>✅ strong, packed"]):::done
  t10 ==>|adds a feature to| utilities
  classDef good fill:#d9f2d9,stroke:#2e7d32,color:#1b3d1b
  classDef mid fill:#fff4cc,stroke:#b38f00,color:#4d3d00
  classDef low fill:#fbdada,stroke:#c62828,color:#4d1010
  classDef done fill:#2e7d32,stroke:#1b5e20,color:#ffffff
  classDef work fill:#1565c0,stroke:#0d47a1,color:#ffffff
  classDef parked fill:#9e9e9e,stroke:#616161,color:#ffffff
  classDef note fill:#eeeeee,stroke:#9e9e9e,color:#333333,stroke-dasharray:4 3
```
