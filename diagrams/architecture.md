# VMware to OpenShift Virtualization Migration - Architecture Diagrams

## 1. High-Level Architecture

```mermaid
graph TB
    subgraph Source["VMware Environment"]
        VC[vCenter Server]
        ESXi1[ESXi Host 1]
        ESXi2[ESXi Host 2]
        VM1[VM 1]
        VM2[VM 2]
        VM3[VM N...]
        VC --> ESXi1
        VC --> ESXi2
        ESXi1 --> VM1
        ESXi1 --> VM2
        ESXi2 --> VM3
    end

    subgraph AAP["Ansible Automation Platform"]
        Controller[AAP Controller]
        EE[Execution Environment]
        Workflows[Workflow Engine]
        Controller --> EE
        Controller --> Workflows
    end

    subgraph Destination["OpenShift Container Platform"]
        OCP[OCP Cluster]
        subgraph OCV["OpenShift Virtualization"]
            MTV[Migration Toolkit]
            CDI[CDI Controller]
            KV[KubeVirt]
        end
        subgraph VMs["Migrated VMs"]
            MVM1[VM 1 - Running]
            MVM2[VM 2 - Running]
            MVM3[VM N - Running]
        end
        OCP --> OCV
        OCV --> VMs
    end

    subgraph AI["AI Layer (Claude)"]
        Assistant[AI Migration Assistant]
    end

    subgraph Integrations["Integration Layer"]
        SNOW[ServiceNow ITSM]
        Dashboard[Migration Dashboard]
        Monitoring[Prometheus + Grafana]
    end

    Assistant -->|"Natural Language Commands"| AAP
    Assistant -->|"Query Status"| Dashboard
    Assistant -->|"Trigger Workflows"| SNOW
    Source -->|"Discovery & Export"| AAP
    AAP -->|"Import & Configure"| Destination
    AAP -->|"Change Requests"| SNOW
    AAP -->|"Status Updates"| Dashboard
    Destination -->|"Metrics"| Monitoring
    SNOW -->|"Approvals"| AAP

    style Source fill:#e74c3c,color:#fff
    style Destination fill:#27ae60,color:#fff
    style AAP fill:#2980b9,color:#fff
    style AI fill:#8b5cf6,color:#fff
    style Integrations fill:#f39c12,color:#fff
```

## 2. Migration Workflow

```mermaid
flowchart TD
    Start([Start Migration]) --> Discovery

    subgraph Phase1["Phase 1: Pre-Migration"]
        Discovery[Discover VMs from vCenter]
        Assess[Assess VM Compatibility]
        Plan[Generate Migration Plan]
        SNOW_CR[Create ServiceNow Change Request]
        Approve{CR Approved?}

        Discovery --> Assess
        Assess --> Plan
        Plan --> SNOW_CR
        SNOW_CR --> Approve
    end

    Approve -->|No| Cancel([Cancel Migration])
    Approve -->|Yes| PreCheck

    subgraph Phase2["Phase 2: Migration Execution"]
        PreCheck[Pre-Migration Checks]
        Snapshot[Create VM Snapshot]
        CreatePlan[Create MTV Migration Plan]
        Execute[Execute Migration]
        Monitor[Monitor Progress]
        Status{Migration Success?}

        PreCheck --> Snapshot
        Snapshot --> CreatePlan
        CreatePlan --> Execute
        Execute --> Monitor
        Monitor --> Status
    end

    Status -->|No| Rollback

    subgraph RollbackPhase["Rollback Phase"]
        Rollback[Revert to Snapshot]
        SNOW_Incident[Create SNOW Incident]
        Notify_Fail[Notify Stakeholders]

        Rollback --> SNOW_Incident
        SNOW_Incident --> Notify_Fail
    end

    Notify_Fail --> End_Fail([End - Failed])

    Status -->|Yes| Validate

    subgraph Phase3["Phase 3: Post-Migration"]
        Validate[Validate VM on OCP-V]
        Network[Verify Network Connectivity]
        Storage[Verify Storage]
        App[Application Health Check]
        Monitor_Setup[Configure Monitoring]
        SNOW_Close[Close Change Request]
        Dashboard_Update[Update Dashboard]
        Cleanup[Cleanup VMware Snapshot]

        Validate --> Network
        Network --> Storage
        Storage --> App
        App --> Monitor_Setup
        Monitor_Setup --> SNOW_Close
        SNOW_Close --> Dashboard_Update
        Dashboard_Update --> Cleanup
    end

    Cleanup --> End_Success([End - Success])

    style Phase1 fill:#3498db22,stroke:#3498db
    style Phase2 fill:#e67e2222,stroke:#e67e22
    style Phase3 fill:#27ae6022,stroke:#27ae60
    style RollbackPhase fill:#e74c3c22,stroke:#e74c3c
```

## 3. AAP Workflow Template

```mermaid
graph LR
    subgraph WF["AAP Migration Workflow"]
        JT1[Job: VM Discovery]
        JT2[Job: Compatibility Check]
        JT3[Job: SNOW Change Request]
        JT4{Approval Node}
        JT5[Job: Pre-Migration Snapshot]
        JT6[Job: Execute Migration]
        JT7[Job: Post-Migration Validation]
        JT8[Job: Setup Monitoring]
        JT9[Job: SNOW Close CR]
        JT10[Job: Rollback]
        JT11[Job: SNOW Create Incident]

        JT1 -->|Success| JT2
        JT2 -->|Success| JT3
        JT3 -->|Success| JT4
        JT4 -->|Approved| JT5
        JT4 -->|Denied| JT11
        JT5 -->|Success| JT6
        JT6 -->|Success| JT7
        JT6 -->|Failure| JT10
        JT7 -->|Success| JT8
        JT7 -->|Failure| JT10
        JT8 -->|Success| JT9
        JT10 -->|Always| JT11
    end

    style JT1 fill:#3498db,color:#fff
    style JT2 fill:#3498db,color:#fff
    style JT3 fill:#f39c12,color:#fff
    style JT4 fill:#9b59b6,color:#fff
    style JT5 fill:#e67e22,color:#fff
    style JT6 fill:#e74c3c,color:#fff
    style JT7 fill:#27ae60,color:#fff
    style JT8 fill:#27ae60,color:#fff
    style JT9 fill:#27ae60,color:#fff
    style JT10 fill:#e74c3c,color:#fff
    style JT11 fill:#e74c3c,color:#fff
```

## 4. Dashboard Architecture

```mermaid
graph TB
    subgraph Backend["Dashboard Backend (Flask)"]
        API[REST API]
        DB[(SQLite/PostgreSQL)]
        WS[WebSocket Server]
        API --> DB
        WS --> DB
    end

    subgraph Frontend["Dashboard Frontend"]
        UI[Web UI - Bootstrap 5]
        Charts[Chart.js Visualizations]
        RT[Real-time Updates]
        UI --> Charts
        UI --> RT
    end

    subgraph DataSources["Data Sources"]
        AAP_CB[AAP Callback Plugin]
        SNOW_API[ServiceNow API]
        PROM[Prometheus API]
        VCSA[vCenter API]
        OCP_API[OpenShift API]
    end

    DataSources -->|Push/Pull| Backend
    Backend -->|REST + WebSocket| Frontend

    style Backend fill:#2c3e50,color:#fff
    style Frontend fill:#2980b9,color:#fff
    style DataSources fill:#27ae60,color:#fff
```

## 5. Monitoring Stack

```mermaid
graph LR
    subgraph OCP["OpenShift Cluster"]
        KV_VM[KubeVirt VMs]
        NE[Node Exporter]
        VE[virt-handler Metrics]
        KV_VM --> NE
        KV_VM --> VE
    end

    subgraph MonStack["Monitoring Stack"]
        Prom[Prometheus]
        AM[AlertManager]
        Grafana[Grafana Dashboards]
        Prom --> AM
        Prom --> Grafana
    end

    subgraph Alerts["Alert Destinations"]
        Email[Email]
        Slack[Slack]
        SNOW_Alert[ServiceNow]
        PD[PagerDuty]
    end

    OCP -->|Metrics| Prom
    AM -->|Notifications| Alerts

    style OCP fill:#e74c3c,color:#fff
    style MonStack fill:#2980b9,color:#fff
    style Alerts fill:#f39c12,color:#fff
```

## 6. ServiceNow Integration Flow

```mermaid
sequenceDiagram
    participant AAP as Ansible AAP
    participant SNOW as ServiceNow
    participant Approver as Change Approver
    participant OCP as OpenShift

    AAP->>SNOW: Create Change Request (RFC)
    SNOW->>Approver: Send Approval Notification
    Approver->>SNOW: Approve/Reject
    SNOW->>AAP: Webhook: Approval Status

    alt Approved
        AAP->>AAP: Execute Migration
        AAP->>SNOW: Update CR: In Progress
        AAP->>OCP: Migrate VM
        OCP->>AAP: Migration Complete
        AAP->>SNOW: Update CR: Complete
        AAP->>SNOW: Attach Migration Report
    else Rejected
        AAP->>SNOW: Update CR: Cancelled
    end

    alt Migration Failed
        AAP->>SNOW: Create Incident (INC)
        AAP->>SNOW: Link INC to CR
        AAP->>SNOW: Update CR: Failed
    end
```
