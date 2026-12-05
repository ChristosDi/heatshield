# HeatShield — UI Prototype v1.0

## Project Overview

HeatShield is a heatwave support coordination system designed to assist staff with managing support requests, cooling centres, bookings and operational resources during periods of extreme heat.

The original application was developed collaboratively as part of the COM6402 Agile Programming module at university.

This prototype represents an independent, post-project development initiative focused on enhancing the user experience, accessibility, operational visibility and decision-support capabilities of the original application.

## Project Status

| Attribute | Details |
|---|---|
| Version | UI Prototype v1.0 |
| Development status | Functional prototype |
| Branch | `prototype/heatshield-ui` |
| Version tag | `ui-prototype-v1.0` |
| Automated Django tests | 146 passed |
| Django system checks | Passed |
| Last verified | 5 December 2026 |
| Deployment | Local development environment |

## Development Objectives

- Modernise the existing user interface.
- Improve usability across desktop, tablet and mobile devices.
- Improve interface accessibility.
- Provide interactive operational analytics.
- Support staff with operational prioritisation.
- Improve visibility of cooling-centre capacity.
- Introduce geographical demand and capacity visualisation.
- Maintain compatibility with the existing backend architecture.
- Preserve the original group project independently of prototype development.

## Key Features

### Modernised User Interface

- Redesigned application layout.
- Consistent visual styling and navigation.
- Responsive sidebar navigation.
- Improved dashboard cards and information hierarchy.
- Clearer presentation of operational information.

### Operational Dashboard

- Support request statistics.
- Outstanding and completed request summaries.
- Priority-based request indicators.
- Interactive operational analytics.
- Improved visibility of urgent and high-priority requests.

### Support Request Management

- Structured presentation of support requests.
- Request filtering and status visibility.
- Improved request detail presentation.
- Operational prioritisation indicators.

### Cooling-Centre Management

- Cooling-centre capacity visualisation.
- Operational capacity alerts.
- Improved presentation of centre information.
- Booking and resource availability visibility.

### Geographical Overview

- Area-based demand visualisation.
- Geographical distribution of support requests.
- Cooling-centre capacity summaries.
- Interactive demonstration map.
- Area-based filtering.
- Aggregated operational information designed to minimise unnecessary exposure of personal data.

The geographical visualisation uses a tile-free demonstration map and should not be interpreted as a production geographical information system (GIS).

### Responsive Design and Accessibility

- Improved mobile navigation.
- Responsive page layouts.
- Improved visual hierarchy.
- Accessibility-focused interface enhancements.
- Consistent presentation across supported screen sizes.

## Technical Architecture

The prototype retains the existing separation between the frontend application and backend API.

| Layer | Technology |
|---|---|
| Frontend application | Django |
| Backend API | Flask |
| Programming language | Python |
| Object-relational mapping | SQLAlchemy |
| Interface styling | HTML, CSS and Bootstrap |
| Client-side interactivity | JavaScript |
| Automated testing | pytest |
| Version control | Git and GitHub |
| Development workspace isolation | Git worktrees |

### Architectural Approach

The prototype builds upon the existing application architecture rather than replacing the backend.

The Django application provides the user interface and communicates with the Flask API to retrieve and manage operational information.

Prototype enhancements primarily focus on the presentation layer, operational analytics, geographical aggregation and user experience.

## Project Structure

```text
heatshield-ui-prototype/
├── api/
├── docs/
│   ├── api/
│   ├── design/
│   ├── evaluation/
│   └── prototype/
│       └── screenshots/
├── web/
│   ├── dashboard/
│   │   ├── static/
│   │   ├── templates/
│   │   └── tests/
│   ├── templates/
│   └── manage.py
├── .env.example
├── .gitignore
├── requirements.txt
├── README.md
└── README-PROTOTYPE.md
```

The screenshots directory is intended for portfolio evidence. Git does not track empty directories.

## Version Control and Development Isolation

The prototype is maintained on a dedicated Git branch:

```text
prototype/heatshield-ui
```

Git worktrees are used to maintain separate working directories for the original application and prototype. This approach enables independent development without merging prototype changes into the original group project's main branch.

Git worktrees isolate working directories, not running services or databases. Runtime isolation must be configured separately.

[View the prototype branch on GitHub](https://github.com/ChristosDi/heatshield/tree/prototype/heatshield-ui).

## Installation and Local Development

The prototype is intended to run in a local development environment. The Django interface has been run at:

```text
http://127.0.0.1:8002
```

To obtain the prototype source code in a new directory:

```bash
git clone --branch prototype/heatshield-ui https://github.com/ChristosDi/heatshield.git heatshield-ui-prototype
cd heatshield-ui-prototype
```

Repository access is required if the repository is private.

Refer to the original [README.md](README.md), `requirements.txt` and `.env.example` for the existing project configuration. Do not commit local `.env` files or credentials.

The prototype-specific dependency installation, Flask port, database isolation, environment configuration and complete startup procedure remain to be verified and documented. The clone commands alone do not constitute a complete installation procedure.

## Testing and Quality Assurance

Automated testing was used to support regression testing and verify prototype functionality.

The following commands were executed from the `web` directory with the development environment activated:

```bash
python manage.py check
python -m pytest -q
git diff --check
```

### Verified Results

```text
System check identified no issues (0 silenced).
146 passed in 4.41s
```

These results were recorded on 5 December 2026 for the prototype version preserved at commit `0c16bd8`.

The geographical overview includes dedicated tests covering:

- Authentication requirements.
- Area-based filtering.
- Aggregated operational information.
- Capacity calculations.
- Empty and unavailable data.
- Invalid API responses.
- API failure handling.
- Privacy-conscious data presentation.

These results relate to the Django application and do not constitute production readiness or security certification.

## Development History

| Commit | Description |
|---|---|
| `17c327f` | Complete HeatShield portfolio UI redesign |
| `63ccf35` | Improve mobile usability and interface accessibility |
| `462d306` | Add interactive operational dashboard analytics |
| `d36d33b` | Add operational prioritisation and capacity alerts |
| `e7005bc` | Add geographical demand and capacity dashboard |
| `0c16bd8` | Update prototype version label |

## Version Milestone

The tested prototype is preserved using the annotated Git tag `ui-prototype-v1.0`.

[View HeatShield UI Prototype v1.0](https://github.com/ChristosDi/heatshield/tree/ui-prototype-v1.0).

Subsequent documentation updates are maintained on the prototype branch without changing the tagged version.

## Application Screenshots

Portfolio screenshots are planned for the following interfaces. Image availability has not yet been verified. The expected files are listed below; the embedded image references are commented out until the corresponding files have been saved.

| Interface | Expected filename |
|---|---|
| Operational dashboard | `dashboard.png` |
| Support request management | `support-requests.png` |
| Support request details | `request-details.png` |
| Cooling-centre management | `cooling-centres.png` |
| Booking creation | `booking-creation.png` |
| Reporting interface | `reports.png` |
| Geographical overview | `geographical-overview.png` |
| Mobile responsive interface | `mobile-dashboard.png` |

Screenshots should use demonstration data only, without personal information, credentials or authentication tokens.

<!-- Remove the comment markers once the corresponding images are available.
### Operational Dashboard

![Operational Dashboard](docs/prototype/screenshots/dashboard.png)

### Support Request Management

![Support Requests](docs/prototype/screenshots/support-requests.png)

### Support Request Details

![Request Details](docs/prototype/screenshots/request-details.png)

### Cooling-Centre Management

![Cooling Centres](docs/prototype/screenshots/cooling-centres.png)

### Booking Creation

![Booking Creation](docs/prototype/screenshots/booking-creation.png)

### Reporting Interface

![Reports](docs/prototype/screenshots/reports.png)

### Geographical Overview

![Geographical Overview](docs/prototype/screenshots/geographical-overview.png)

### Mobile Responsive Interface

![Mobile Dashboard](docs/prototype/screenshots/mobile-dashboard.png)
-->

## Software Engineering Practices

The prototype demonstrates the application of:

- Separation of concerns.
- Modular software development.
- Incremental feature implementation.
- Automated regression testing.
- Defensive programming.
- Graceful handling of unavailable data.
- Responsive interface design.
- Accessibility-conscious development.
- Privacy-conscious data presentation.
- Git branching and development isolation.
- Technical documentation.

## Known Limitations

- The application is currently a local development prototype.
- The demonstration map is not a production GIS solution.
- Complete prototype-specific installation instructions remain to be verified.
- Production deployment and infrastructure configuration are outside the current prototype scope.
- Formal accessibility compliance testing has not been established.
- Full production security and performance assessments have not been established.

## Future Development

Potential future enhancements include:

- Integration with production geographical information services.
- Real-time operational dashboard updates.
- Historical demand analysis.
- Predictive resource allocation.
- Advanced cooling-centre capacity forecasting.
- Automated accessibility auditing.
- Continuous integration and deployment pipelines.
- Containerised development and deployment.
- Production hosting.

## Attribution

The original HeatShield application was developed collaboratively as part of the COM6402 Agile Programming group project.

The original architecture, backend functionality and existing application features remain attributable to the respective Scrum team contributors.

The subsequent UI prototype enhancements are maintained separately as an individual software engineering portfolio initiative.

The original project documentation remains available in [README.md](README.md).

## Disclaimer

This prototype is intended for educational, demonstration and software engineering portfolio purposes.

It is not currently intended for live emergency response coordination or production use.
