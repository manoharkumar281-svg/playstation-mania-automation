# Private Looker Studio view

The deployable code scaffolds a private Google Sheet; it does not create a Looker Studio report in your personal account. Create the report once after the Sheet is initialized:

1. Sign in with personal Gmail and open Looker Studio.
2. Create a report and add the private PlayStation Mania Google Sheet as its data source. Select `Dashboard`, `YouTube Daily`, `Instagram Daily`, `Facebook Daily`, `Today Schedule`, `Agent Status`, `Pipeline`, `Activity Log`, and `Playbook` as needed.
3. Add scorecards for subscribers, the eligible-hours target and latest data timestamp. Keep the note visible that YouTube API watch-hour estimates are not the Earn-tab eligible total.
4. Add date-series charts for platform metrics, a status table for today's schedule and the pipeline, and a KPI/status table for agent responsibilities.
5. Restrict the report and its data source to your personal Google account. Do not enable public link sharing.

The Instagram and Facebook tabs are empty schemas until metrics collection is implemented and authorized. Do not interpret blank cells as zero. The Sheet's `Instructions` tab is polled by the current scheduler; only `AI_DRAFT` is handled, and generated drafts are saved for review rather than published.
