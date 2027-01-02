# GovAPI Bell

GovAPI Bell helps you answer “When did we first see this change?” A local supplier can keep the first observation of a public contract award. A buyer checking a supplier abroad can keep the first time its team saw the dates on a product certificate. Reading the same result again preserves that history. [Ghana award example](https://github.com/yellow444/govapi-core/blob/main/docs/countries/gh/README.md) · [UAE certificate example](https://github.com/yellow444/govapi-core/blob/main/docs/countries/ae/README.md)

Bell also imports supported government notices. It stores the archive locally in SQLite and exports JSON for GovAPI Core and read-only MCP clients. Each archive belongs to one country, organization and environment.

[GovAPI Hub](https://yellow444.github.io/govapi/) · Installation, a public NSW planning example and the monitoring pilot request form.

Voyage operators in Dominica, Grenada and Saint Lucia can archive a matched CARICOM MDEX TEST receipt with its processing outcome and the provider’s receipt-email indicator. [Set up a voyage receipt](SINGLE_ORGANIZATION.md#caricom-mdex-test-voyage-receipts)

[Contribute an importer or fix](CONTRIBUTING.md) · [Public task board](https://github.com/users/yellow444/projects/7) · [Roadmap and goals](https://github.com/yellow444/govapi-core/blob/main/docs/project/ROADMAP.md)

## Quick start

Use Git and Python 3.11 or later. The demo uses the Python standard library and the synthetic export included in the repository.

```powershell
git clone https://github.com/yellow444/govapi-bell.git
Set-Location govapi-bell
python .\bell.py --db demo.sqlite --input demo.ru.json --output feed.json
python .\bell.py --db demo.sqlite --input demo.ru.json --output feed.json
Get-Content .\feed.json
```

On a fresh archive, the first import prints `Bell: added 2, total 2`. The second prints `Bell: added 0, total 2`. Use a new database path to repeat the demonstration with an empty archive.

To display this export in Core, clone both repositories as siblings and follow [Add the Bell demo feed](https://github.com/yellow444/govapi-core#add-the-bell-demo-feed). The demo feed belongs to the Russia plugin.

The [single-organization guide](SINGLE_ORGANIZATION.md) covers archive isolation, repeat imports, verification in Core, and the checks to complete before connecting a provider.

## Germany FIT-Connect TEST

Core reads verified FIT-Connect submission events and passes a normalized snapshot to Bell for one local organization. Enable it with the [Germany setup in Core](https://github.com/yellow444/govapi-core/blob/main/docs/countries/de/README.md#connect-bell-for-one-test-organization). Bell receives event types, timestamps, and local references. OAuth credentials and provider case and submission IDs stay in Core.

For local integrations, use `--input -` to read a snapshot from standard input and `--output -` to return the archived JSON on standard output. In stdout mode, import counts go to standard error. File input and export remain available.

Use `--db <archive> --read --output -` to read the latest 25 notification rows from an existing archive in read-only mode. The optional `--limit` accepts 1 to 100. [Core's local MCP server](https://github.com/yellow444/govapi-core/blob/main/MCP.md) uses this mode.

## Serbian SEF DEMO invoice changes

Use `--provider-events rs --environment test` with an invoice alias configured for a recent past date in Core. Bell archives the selected invoice's status changes. It preserves SEF's time and when the organization first observed each event. [Issuer and Bell setup](https://github.com/yellow444/govapi-core/blob/main/docs/countries/rs/README.md)

## GOV.UK Notify and GC Notify

For the UK HMRC VAT sandbox, use `--hmrc-vat-receipt` with the local VAT alias from Core. Bell archives HMRC's processing time after Core verifies the taxpayer path, period and nine filed values. [HMRC VAT setup](https://github.com/yellow444/govapi-core/blob/main/docs/countries/gb/HMRC_VAT.md)

Use Bell with a configured local Core instance to check delivery of an existing notification in the United Kingdom or Canada. Each distinct delivery status that you observe gets one archive row with its first local observation time. A repeat lookup of the same status preserves the original row. See [Observe a Notify delivery](SINGLE_ORGANIZATION.md#5-observe-a-notify-delivery).

## Provider events and receipts

French dossier milestones, Czech ISDS delivery events and Finnish Suomi.fi outbound events can also be archived for a configured record. Bell preserves the timestamps supplied by each provider and deduplicates repeated reads. [Archive dated provider events](SINGLE_ORGANIZATION.md#6-archive-dated-provider-events)

In the Democratic Republic of the Congo, Bell records when one organization first observes the matched e-DEF TEST confirmation created in Core. [DGI e-DEF setup](https://github.com/yellow444/govapi-core/blob/main/docs/countries/cd/README.md)

Bhutan’s Department of Surface Transport bid acceptance and a Kosovo PPRC archived award each produce a first local observation for a selected supplier. In Saint Vincent and the Grenadines, Bell observes the published licence year for the selected insurer and class. [Bhutan](https://github.com/yellow444/govapi-core/blob/main/docs/countries/bt/MOIT_ACCEPTANCE.md) · [Kosovo](https://github.com/yellow444/govapi-core/blob/main/docs/countries/xk/README.md) · [Saint Vincent and the Grenadines](https://github.com/yellow444/govapi-core/blob/main/docs/countries/vc/README.md)

In Uzbekistan, Bell can record when your exchange first observes either supported NAPP licence reissue, together with the regulator’s order and licence issue dates. In Kuwait, Bell can record the first time your organization sees its Small or Large e-money provider class in the CBK register. [Uzbekistan guide](https://github.com/yellow444/govapi-core/blob/main/docs/countries/uz/README.md) · [Kuwait guide](https://github.com/yellow444/govapi-core/blob/main/docs/countries/kw/README.md)

In Liechtenstein, Bell saves the first time your organization sees a selected trust-company licence change in an FMA quarterly report. A full grant, a restricted grant and a return each keep their own dated outcome. [Liechtenstein guide](https://github.com/yellow444/govapi-core/blob/main/docs/countries/li/README.md)

For [Liberia PPCC tenders](https://github.com/yellow444/govapi-core/blob/main/docs/countries/lr/README.md), configure a numeric tender number in Core and use one Bell database per tender. Bell compares the published status, submission deadline, amendment IDs and dates, and document metadata in the 2026 archive. It hashes metadata rather than file contents. Bell also tracks new or removed awards and changes to suppliers, amount, currency, date and status by award ID. Upgrade Core and Bell together. The first observation with award data establishes a baseline for older archives. Bell compares the buyer, procurement method code and label, enquiry flag, award period, tender value, enquiry dates, tenderer count and sorted list separately. It preserves missing lists as null and explicit empty lists as []. The first observation with these fields establishes a baseline.

Bell also compares the tender description, category, submission methods, eligibility criteria and items by ID. It ignores order changes and records additions, removals and revisions to item descriptions or classifications. The first observation with these fields establishes their baseline. Missing deadlines, estimates and enquiry periods stay null. Upgrade Core and Bell together.

For Liberia buyer searches, upgrade Bell before Core. Map an alias to `buyer:1005` or `buyer:1005?status=active&category=goods&from=2026-07-01&to=2026-12-31` in Core. Poll it with `--public-case lr` and a dedicated database. Bell binds the full query, records the first result and tracks new matches, departures and changes to submission deadlines by tender ID. An unchanged result produces no duplicate notification.

For a Liberia PPCC decision, upgrade Bell before Core. Map an alias to `award:1670` in Core and poll the alias with `--public-case lr` using a dedicated database. Bell records the first observation and tracks changes to the amount, currency, status and description. It rejects a decision that moves to another tender.

For Liberia buyer awards, upgrade Bell before Core. Map an alias to `buyer-awards:1005` in Core and poll the alias with `--public-case lr` using a dedicated database. Bell records the first set of decisions from the 2026 archive and tracks new awards and changes to suppliers, amounts, currencies, dates and statuses by award ID. Repeated polls of the same set produce no duplicate notifications.

For Liberia supplier history, upgrade Bell before Core. Map an alias to `supplier:1195` in Core and poll the alias with `--public-case lr` using a dedicated database. Bell records the first set of awards from the 2026 archive and tracks additions, removals and changes to amounts, currencies, statuses, dates and suppliers by tender and award ID. Repeated polls of the same set produce no duplicate notifications.

For Liberia, upgrade Bell before Core. Bell observes the project ID, budget and tender estimate. It records amount and currency changes and tracks whether the two amounts match. The comparison is null if a value is missing or the currencies differ. The first snapshot with project fields establishes their baseline.

In Liberia and Kyrgyzstan, Bell preserves the award date, the publication or compilation date, and the time the organization first saw the selected record. In the Bahamas, Bell observes an institution's entry in one dated supervisory register, including the liquidation annotation where the Central Bank prints it. [Follow a supplier award](https://github.com/yellow444/govapi-core/blob/main/docs/countries/FOLLOW_A_SUPPLIER_AWARD.md) · [Bahamas register](https://github.com/yellow444/govapi-core/blob/main/docs/countries/bs/README.md)

In Papua New Guinea, Bell records when the organization first observed a public IPA company status. In Solomon Islands it records a status from the operator's saved Company Haus result. In Tonga it records the first match across the two public consumption tax reports. The CT commencement date remains in Core's status result. [Papua New Guinea](https://github.com/yellow444/govapi-core/blob/main/docs/countries/pg/README.md) · [Solomon Islands](https://github.com/yellow444/govapi-core/blob/main/docs/countries/sb/README.md) · [Tonga](https://github.com/yellow444/govapi-core/blob/main/docs/countries/to/README.md)

In Lao PDR and Macao, Bell records the first local observation of a product registration or procurement award. In Benin it can observe the matched DGI confirmation. Samoa and Vanuatu have separate country archives for receipts from the shared TaxCore vendor sandbox. [Benin](https://github.com/yellow444/govapi-core/blob/main/docs/countries/bj/README.md) · [Lao PDR](https://github.com/yellow444/govapi-core/blob/main/docs/countries/la/README.md) · [Macao](https://github.com/yellow444/govapi-core/blob/main/docs/countries/mo/README.md) · [Samoa](https://github.com/yellow444/govapi-core/blob/main/docs/countries/ws/README.md) · [Vanuatu](https://github.com/yellow444/govapi-core/blob/main/docs/countries/vu/README.md)

For a Portuguese FE-AP preproduction invoice, Bell can archive the monitor outcome and a separately matched supplier queue message. The latter carries the technical or buyer status and its document date. In Greece, Bell records the first local observation of a matched ERP invoice. [Portugal](https://github.com/yellow444/govapi-core/blob/main/docs/countries/pt/README.md) · [Greece](https://github.com/yellow444/govapi-core/blob/main/docs/countries/gr/README.md)

For a public policy proposal from Taiwan's JOIN platform, select its fixed Core alias with `--public-case tw --environment prod`. Bell records the first local observation of a supported proposal milestone. [Taiwan setup and dates](https://github.com/yellow444/govapi-core/blob/main/docs/countries/tw/README.md)

For Singapore GeBIZ, use `--public-case sg --environment prod` with a fixed alias for a tender, `agency:ACRA` or `supplier:ALPHA ZETTA PTE. LTD.`. Filtered searches track each tender number and dataset row ID together. Bell records a baseline and then saves a new snapshot when a row appears, disappears or changes. Row order is ignored. Empty or incomplete reads preserve the last snapshot. Upgrade Bell before Core. Older tender archives retain their original fields. Use a separate database and export per alias and for InvoiceNow. [Singapore setup](https://github.com/yellow444/govapi-core/blob/main/docs/countries/sg/README.md#read-a-public-gebiz-tender-result)

For a public Huế municipal field report, use `--public-case vn --environment prod` with a fixed alias. Bell records when the organization first sees a received report, a declined intake or a published handling result. [Viet Nam setup](https://github.com/yellow444/govapi-core/blob/main/docs/countries/vn/README.md)

For a published City of Helsinki feedback record, use `--public-case fi --environment prod` with a fixed Core alias. Bell records when it first observes each city processing status. Keep its archive separate from the organization's Suomi.fi QA events. [Helsinki setup and examples](https://github.com/yellow444/govapi-core/blob/main/docs/countries/fi/HELSINKI_FEEDBACK.md)

For a Sri Lankan RTI Commission order, use `--public-case lk` to record its first local observation. For Maldives tax appeals, use `--public-case mv` and give each Tribunal list its own alias. Both use `--environment prod`. The same appeal can appear in Completed and Ongoing at once. Each observation records what its named register showed. [Sri Lanka setup](https://github.com/yellow444/govapi-core/blob/main/docs/countries/lk/README.md) · [Maldives setup](https://github.com/yellow444/govapi-core/blob/main/docs/countries/mv/README.md)

In Kenya, `--public-case ke --environment prod` observes a published Procurement Administrative Review Board decision by fixed local alias. Bell records the observation time. Core reads the signed decision date from the same document. [Kenya setup](https://github.com/yellow444/govapi-core/blob/main/docs/countries/ke/README.md)

In Uganda, use `--public-case ug --environment prod` for one published PPDA Appeals Tribunal decision. Bell timestamps the observation. Read the order date and the available disposition through Core using the same alias. [Uganda setup](https://github.com/yellow444/govapi-core/blob/main/docs/countries/ug/README.md)

Slovenia's eDavki beta can also archive the timestamp of a matching reply deposited for the original filing. [Slovenia guide](https://github.com/yellow444/govapi-core/blob/main/docs/countries/si/README.md)

Use `receipt_snapshot.py` to match a saved operator receipt to a local alias. Pipe its output to `bell.py --input -`. The archive records the normalized outcome and when Bell first saw it. [Irish customs receipts](https://github.com/yellow444/govapi-core/blob/main/docs/countries/ie/README.md) · [Icelandic document registrations](https://github.com/yellow444/govapi-core/blob/main/docs/countries/is/README.md) · [Singapore government invoice responses](https://github.com/yellow444/govapi-core/blob/main/docs/countries/sg/README.md) · [Mauritius fiscalisation receipts](https://github.com/yellow444/govapi-core/blob/main/docs/countries/mu/README.md)

Panama supports authorization receipts from an invoice certifier. Albania and Montenegro have signed fiscal registration responses with a provider timestamp. [Panama](https://github.com/yellow444/govapi-core/blob/main/docs/countries/pa/README.md) · [Albania](https://github.com/yellow444/govapi-core/blob/main/docs/countries/al/README.md) · [Montenegro](https://github.com/yellow444/govapi-core/blob/main/docs/countries/me/README.md)

For Poland, archive a matched UPO from a synthetic FA(3) TEST operation. For the Netherlands, Jordan and Pakistan, import an authorized notification or invoice response already received by your organization. [Commands and country guides](SINGLE_ORGANIZATION.md#7-import-a-response-your-organization-already-received)

For Nepal, match the outcome of one CBMS sale reporting attempt to the original request and an independent billing record. The source billing profile determines which environment the operator declares. [Nepal guide](https://github.com/yellow444/govapi-core/blob/main/docs/countries/np/README.md)

## Feed contract

A version 1 snapshot contains:

- `schema` as the JSON integer `1`
- `country` as a two-letter lowercase ID such as `ru`
- `organization` as a nonempty ID of up to 64 ASCII letters, digits, underscores, or hyphens, starting with a letter or digit
- `environment` as `demo`, `test`, or `prod`. For Nepal, select `test` or `prod` and include `environment_source: "operator-declared"`.
- `items` as an array of messages with non-blank string `id`, `subject`, and ISO 8601 `received_at` with a timezone

The importer rejects a snapshot whose country, organization, or environment differs from the existing database. It exports the full archive after import. Core accepts `demo` files for matching loaded plugins and can populate a Germany `test` archive through its authorized FIT-Connect adapter.

The project follows the approach of [EPGU Bell](https://github.com/yellow444/epgu-bell), which has its own releases.

## License

Copyright 2026 GovAPI Hub contributors.

GovAPI Bell is licensed under [Apache License 2.0](LICENSE). Individuals and organizations can use, modify, and redistribute it, including for commercial projects, under the license terms.

For live South African eTenders supplier tracking, configure a full OCID under a local alias in [Core](https://github.com/yellow444/govapi-core/blob/main/docs/countries/za/README.md) and run Core. Use a separate database per alias and OCID.

```sh
python bell.py --public-case za --reference purchase --organization office --environment prod --db ../private/purchase.db --output ../private/purchase.json
```

Bell records the first supplier list per award and each change to its set of IDs. Reordering or renaming suppliers leaves the set unchanged. A missing award retains its last observation. Read the history in Bell or its JSON export.

For South Africa, import a selected public award from an original National Treasury monthly eTenders file. Bell records when the organization first observed its active status. [GovAPI operator guide](https://github.com/yellow444/govapi-core/blob/main/docs/countries/za/README.md) · [National Treasury source](https://data.etenders.gov.za/Home/ReleasesFiles)

To follow all procurement and award IDs, use a separate archive and repeat with each monthly file.

```sh
python bell.py --za-monthly ../private/01072026.json --organization office --db ../private/etenders.db --output ../private/etenders.json
```

The first import records all procurement, award and contract IDs. Later imports add new IDs and record changes to each contract's linked award, status, amount, currency, signing date and period dates. Import files in observation order. Missing contracts leave the last observation intact. Existing monthly archives gain contract tracking on the next import. The JSON contains the local history. Use the separate selected award workflow above for Core notifications.

For Guyana, use `--public-case gy` with a fixed local alias to archive the first observation of an EIA exemption notice published by the Environmental Protection Agency. [Operator guide](https://github.com/yellow444/govapi-core/blob/main/docs/countries/gy/README.md)

For Trinidad and Tobago, `--public-case tt` records the first time your organization sees certificate issuance, an Ack/RFI letter or a clarification letter on a fixed EMA clearance application. Core shows the date printed with the status. [EMA clearance guide](https://github.com/yellow444/govapi-core/blob/main/docs/countries/tt/README.md)

For a Zürich infrastructure report, use `--public-case ch` with a fixed city report alias. Bell records the first local observation for each municipal status. [Operator guide](https://github.com/yellow444/govapi-core/blob/main/docs/countries/ch/ZURICH_REPORTS.md)

Use `--provider-events my` with `my-pilot-invoice` and `--environment test` to archive the validation time of the synthetic invoice submitted by the operator's Malaysia sandbox ERP. [MyInvois pilot](https://github.com/yellow444/govapi-core/blob/main/docs/countries/my/README.md)

Keep the Malaysia feed and database outside Git. The export includes a local fingerprint that ties it to the submitted invoice. To upgrade an earlier feed offline, run `python bell.py --db "<original Bell database>" --read --output "<local feed>"`. Core checks this fingerprint whenever it displays a feed alongside an active pilot. A bound export can also be read on its own.

## Italy App IO sandbox

An authorized App IO sandbox sender can archive the creation time of its single synthetic message from Core. The command reads the message without contacting a recipient. The archive pins the original message and service. Use one external directory per organization.

```sh
python bell.py --provider-events it --reference my-io-test --organization local-team --environment test --db "/absolute/path/to/io-pilot/bell.sqlite" --output "/absolute/path/to/io-pilot/bell.json"
```

Select the same archive and export on subsequent reads. Core and the read-only MCP expose the provider creation time. [App IO pilot and verification](https://github.com/yellow444/govapi-core/blob/main/docs/countries/it/README.md)

## Botswana CCA merger decisions

Run `--public-case bw --reference my-merger --environment prod` against Core after configuring a locally retained original decision PDF. Use a single organization alias and an external Bell database. Its observation time records when that organization first read the supported approval in the saved file. The PDF's closing dateline is available separately in Core. [Botswana guide](https://github.com/yellow444/govapi-core/blob/main/docs/countries/bw/README.md)

## Türkiye Competition Board merger decisions

Use `--public-case tr --reference my-merger --environment prod` against Core with the selected decision configured locally. Give the organization its own database. Bell preserves the first observation of the Board's express authorization. Core separately reports the calendar decision date. [Türkiye guide](https://github.com/yellow444/govapi-core/blob/main/docs/countries/tr/README.md)

## Republic of the Congo · SFEC sandbox

Use `--provider-events cg --environment test --reference my-sfec-test` with a single organization and its own private database after Core has matched the synthetic invoice to SFEC's certification receipt. Bell archives the provider's certification time and preserves it on repeat reads. [SFEC setup and operator check](https://github.com/yellow444/govapi-core/blob/main/docs/countries/cg/README.md)

## Niger · Retained SECeF sale close

Use `--provider-events ne` to capture the first local observation of a matched 38h sale-close response. A rerun keeps the same UTC time. The receipt's issue time comes from the device. The DGI publisher example passed as `demo`. [Operator guide](https://github.com/yellow444/govapi-core/blob/main/docs/countries/ne/README.md)

## Rwanda · Retained Test VSDC receipt

Use `--provider-events rw --reference my-receipt --environment test` for one organization's selected normal sale. Core checks an existing VSDC request, its response and the independently printed receipt. Bell keeps the device's local receipt time and its first UTC observation. The operator declares the installation's test environment. [Rwanda guide](https://github.com/yellow444/govapi-core/blob/main/docs/countries/rw/README.md)

## Peru · SUNAT summary receipts

Use `--provider-events pe --reference daily-summary --environment test` for a summary and ticket configured in Core. After SUNAT returns a matching CDR, Bell records whether it accepted or rejected that summary, its receipt generation date and the organization's first observation in UTC. [Peru guide](https://github.com/yellow444/govapi-core/blob/main/docs/countries/pe/README.md)
## Lesotho · One online receipt

Configure the signed acknowledgement, its original request and the RSL signing certificate in Core. With Core running, poll the private alias for one organization.

```sh
python bell.py --provider-events ls --reference my-receipt --organization my-office --environment test --core-port 8765 --db "<private-path>/receipt.sqlite" --output "<private-path>/receipt-feed.json"
```

The archive records the first local observation after Core verifies the acknowledgement. Repeated polls retain its original UTC time. Use the same environment and case mapping when opening that archive in Core. A specimen and its locally generated signer use the separate `specimen` environment. RSL’s published hash-only example and its offline file status route can be read through Core. [Lesotho guide](https://github.com/yellow444/govapi-core/blob/main/docs/countries/ls/LEKUKA.md)


## Ethiopia · Receipt-book print orders

Use `--public-case et --reference my-order --environment prod` with a ministry receipt-book order configured in Core. A local archive keeps the first observation of each explicit print status for that order. The observation time comes from Bell. Verify collection or an individual EIMS invoice separately. [Ethiopia guide](https://github.com/yellow444/govapi-core/blob/main/docs/countries/et/README.md)

## Grenada · Insurance broker registration notices

Use `--public-case gd --reference my-broker --environment prod` with a selected GARFIN notice configured in Core. Bell records when the organization first observed the published result. The signed notice date and the date of registration expiry or requested cancellation remain visible after restart. [Grenada guide](https://github.com/yellow444/govapi-core/blob/main/docs/countries/gd/README.md)

## Lebanon · Published lot award and signing

Configure one lot in Core and archive it for your organization with `--public-case lb --reference my-lot --environment prod`. Bell can retain the first local observation of the published award and later notice of contract signing for the same lot. It preserves the original observation times on repeat and asks for review if either published stage date changes. The archive reflects public procurement notices. A bidder can confirm delivery with its own award letter or other correspondence. [Lebanon setup and evidence](https://github.com/yellow444/govapi-core/blob/main/docs/countries/lb/README.md)

## Madrid protection actions

An organization can archive published actions for one international trademark registration and one designated office. Configure a local alias in Core with an official Madrid XML extract. Run the command below and keep the database and feed outside the checkouts.

```text
python bell.py --madrid ch --reference my-mark --organization my-office --environment prod --core-port 8765 --db <local-db> --output <local-feed>
```

Point Core at the exported file with `--madrid-feed <local-feed>`. Run the import again with a newer official extract to record additional supported actions. Bell preserves the first local observation time and that observation's extract date. The extract supplies the record date from REGRDAT, publication date from PUBDATE and any notification date from NOTDATE. A changed or newly supplied date for an existing document causes Bell to keep the prior archive and reject the incoming import for review. The notification date describes WIPO's record of the action. Delivery to your organization remains a separate check. This history covers supported published protection actions. A statement or refusal requires reading the relevant office's decision for its exact scope. [Madrid Monitor and transaction glossary](https://www3.wipo.int/madrid/monitor/en/)

## National domain disputes

Use the country code `fm`, `pw`, `so`, `tj`, `tm`, `tv` or `ve` with `--public-case` to retain the WIPO outcome for one configured domain and complainant. Run the same command with the same database to retain the original local observation time. The country guide lists the outcomes established for that jurisdiction. [WIPO setup and national guides](https://github.com/yellow444/govapi-core/blob/main/docs/countries/WIPO_DOMAIN_CASES.md)

## Qatar domain disputes

Use `--public-case qa --reference my-domain --environment prod` with one organization alias, a dedicated local database and the WIPO case configured in Core. Bell records when the organization first observed the published outcome. The export includes a decision date for a transfer order and no date for an index-only termination. The archive describes publication evidence. The parties' direct communications and registry implementation remain separate. [WIPO Qatar procedure](https://www.wipo.int/en/web/amc/domain-name-disputes/cctld/qa/index) · [WIPO public case search](https://www.wipo.int/en/web/amc/domain-name-disputes/search/index)

## United States · Chicago 311

Configure a live Chicago 311 case under a private alias in Core. With Core running, record what the city currently publishes for that case.

```sh
python bell.py --public-case us --reference my-request --organization my-office --environment prod --core-port 8765 --db "<private-path>/chicago.sqlite" --output "<private-path>/chicago-feed.json"
```

Use one database per organization and case. Bell records the first local observation of each published status, including **Open**, **Completed**, **Canceled** and **Closed**. The first poll may already show a completed case. A later poll can add a newly seen status. Repeated polls retain its first observation time in UTC. The public dataset has its own update schedule, and applicant notification requires separate evidence. Polling a saved Core export cannot create a Bell event. [City of Chicago 311 Service Requests](https://data.cityofchicago.org/Service-Requests/311-Service-Requests/v6vf-nfxy)

## Burkina Faso billing software approval

Select an existing DGI application in Core. Bell records its approval date and the first time your organization observed the public decision, with one application per local archive. Run `python bell.py --public-case bf --reference my-software --organization my-office --environment prod --core-port <port> --db <local-db> --output <local-feed>`. After restarting Core with this feed, read it through the screen or MCP. A supplier can compare the result with its separate DGI notification. [Core setup and invoice verification](https://github.com/yellow444/govapi-core/blob/main/docs/countries/bf/README.md)

## Record one VIES check for one organization

A supplier can record a manual VAT registration check for a customer involved in its own qualifying cross-border transaction. Anyone can try the European Commission's public TEST examples. Start a matching Core checkout with the issuer plugin, for example `python serve.py --plugin plugins/de.json`. From the Bell checkout, run one check with a neutral organization alias and private output paths.

```sh
python bell.py --vies de --reference test-valid --environment test --organization my-office --db ../private/vies.sqlite --output ../private/vies.json
```

For the negative example, select `test-invalid` and use a separate database and export. Each database belongs to one organization, issuer, environment and counterparty. It keeps the result, the VIES check date and the first local observation time for that result on that date. Repeating the same observation preserves its original time. A service fault creates no observation. To reopen the archive offline, run `python bell.py --read --db ../private/vies.sqlite --output ../private/vies.json`.

Connect the export with Core's `--vies-feed ../private/vies.json`. Select the same issuer and alias and use **Read local Bell observations**, or call `list_notifications(country="de", reference="test-valid", source="vies")` from MCP. Production archives require the supplier's privately configured alias and a separate operator-owned binding key. The key stays with Core. [VIES setup and key instructions](https://github.com/yellow444/govapi-core/blob/main/docs/countries/VIES_BELL.md)

## Kiribati procurement award

A supplier can retain the first local observation of a medium-value award in Kiribati's 2024 register. Configure the invitation and supplier under a private alias in Core. With Core running, run `python bell.py --public-case ki --reference my-tender --organization my-office --environment prod --db /private/ki-award.sqlite3 --output /private/ki-award.json`. Reopen Core with the same status configuration and `--bell-feed /private/ki-award.json`. A bot can request `list_notifications(country="ki", reference="my-tender")`. A repeated check preserves the original observation time. The supplier can confirm delivery of its formal award letter from its own correspondence. [Kiribati setup and evidence](https://github.com/yellow444/govapi-core/blob/main/docs/countries/ki/README.md)

### Nicaragua · La Gaceta

Configure a local notice alias using the [Core guide](https://github.com/yellow444/govapi-core/blob/main/docs/countries/ni/LA_GACETA.md). Run the following command once for a baseline and repeat it to track intake date, procedure type, publication status, issue, publication date and errata. Bell records changes to the linked edition and discrepancies in the issue or date, including their resolution. Existing archives remain readable.

```sh
python bell.py --db /private/notice.sqlite --public-case ni --reference my-notice --organization office --environment prod --output /private/notice.json
```

Keep one archive per notice. An unchanged response adds no entry. A failed lookup leaves the last observation intact.

### Djibouti · CNMP procurement

Configure a local alias for a five-digit reference such as `01928` in [Core](https://github.com/yellow444/govapi-core/blob/main/docs/countries/dj/README.md). Use one archive per alias.

```sh
python bell.py --public-case dj --reference purchase --organization office --environment prod --db /private/purchase.sqlite --output /private/purchase.json
```

Repeat the command to compare the procurement status and each lot's supplier, amount and award date. The first read records a baseline. A change or reversion creates one complete observation. Reordering lots has no effect. If a lot disappears, the card changes identity or Core cannot verify the results against the first three register pages, Bell keeps the previous history.

### Luxembourg · public petitions

Configure `{"lu":{"my-petition":"live:3587"}}` in [Core](https://github.com/yellow444/govapi-core/blob/main/docs/countries/lu/README.md). Use one archive per petition. Bell records the initial observation and changes to the stage, filing date, collection start, electronic signature count, valid signature count or threshold. An unpublished count is distinct from zero. Existing stage-only archives remain readable.

```sh
python bell.py --public-case lu --reference my-petition --organization office --environment prod --db /private/petition.sqlite --output /private/petition.json
```

### Bosnia and Herzegovina · e-Nabavke procurement

Configure a fixed record ID in [Core](https://github.com/yellow444/govapi-core/blob/main/docs/countries/ba/README.md). Use a bare ID for an award notice, `termination:37310` for a termination notice or `contract:1039716` for a lot contract. Keep a separate archive per alias.

```sh
python bell.py --public-case ba --reference my-termination --organization office --environment prod --db /private/termination.sqlite --output /private/termination.json
```

The first read records a baseline. Repeat the command to compare the record fields and the full update timestamp. A return to an earlier value creates a new observation. An unsuccessful read leaves the existing archive intact.

For a procedure, map `my-procedure` to `procedure:2797208` in Core and use that alias with its own database and export. Bell tracks the source status, submission deadline, bid opening and the full set of award and termination notices. Each observation retains both kinds when present, as for `procedure:2767307`. Reordering the notices alone adds no observation.

For lots, map `my-lots` to `lots:2797208` in Core and use a separate database and export. Bell tracks each lot ID, number, status, estimated value, submission and documentation deadlines, bid opening, complaint flag and CPV codes including the main code flag. Each observation includes numbered lots and separate unnumbered rows. A change to one lot triggers a new snapshot. Reordering alone does not.

Bell also tracks each criterion by ID, including its type, unit and percentage weight. For `lots:2003969`, the unnumbered row carries price (80%) and delivery (20%). Older observations remain readable and omit `criteria`. The first read with the updated Core adds a baseline with criteria, even if the list is empty. Update Bell before Core.


### Brunei Court of Appeal

Configure a fixed judgment slug in [Core](https://github.com/yellow444/govapi-core/blob/main/docs/countries/bn/README.md) and use one archive per alias.

```sh
python bell.py --db /private/appeal.sqlite --public-case bn --reference my-appeal --organization office --environment prod --output /private/appeal.json
```

Bell records the first decision date and PDF SHA-256 digest. It adds an observation when either changes, even if the PDF URL stays the same. A failed read leaves the archive intact.

### San Marino · UPTE

Configure the meeting date and resolution number in [Core](https://github.com/yellow444/govapi-core/blob/main/docs/countries/sm/README.md). Use one archive per resolution.

```sh
python bell.py --db /private/resolution.sqlite --public-case sm --reference my-resolution --organization office --environment prod --output /private/resolution.json
```

Bell records the first publication date and PDF digest, then changes to either value. A replacement at the same URL is detected by its SHA-256 digest. The archive stores the observation and local alias. Failed reads leave the previous observation intact.

### Jamaica · GoJEP

Configure a procurement number or a PDF ID and tender reference in [Core](https://github.com/yellow444/govapi-core/blob/main/docs/countries/jm/README.md). Use one archive per reference.

```sh
python bell.py --db /private/award.sqlite --public-case jm --reference my-award --organization office --environment prod --output /private/award.json
```

Bell records the first published contract award date and each change from the last observation, including a return to a previous date. A failed lookup leaves the archive intact. The date describes the award in the GoJEP notice.

### Hong Kong · Town Planning Board

Configure the quarter, section and application under a local alias in [Core](https://github.com/yellow444/govapi-core/blob/main/docs/countries/hk/README.md). Use one archive per selection.

```sh
python bell.py --db /private/planning.sqlite --public-case hk --reference my-planning-case --organization office --environment prod --output /private/planning.json
```

For a single report Bell records the first read and changes to the latest decision or date. For a history, configure a range such as `2026-Q1..2026-Q3|A/K1/273` in Core. Bell records each meeting by date and statutory section, including S17 reviews. Repeating the same history adds nothing. A revised outcome adds one observation. Extend the end quarter with the same alias, application and start quarter. Use a separate archive for a different selection. Preserve the DATA.GOV.HK and Town Planning Board credit in the feed.

### Belgium · Brussels OpenPermits

Configure a public regional PU reference under a local alias in [Core](https://github.com/yellow444/govapi-core/blob/main/docs/countries/be/README.md). Use one archive per permit.

```sh
python bell.py --db /private/permit.sqlite --public-case be --reference my-permit --organization office --environment prod --output /private/permit.json
```

Bell records the first read and changes to the French status or published decision notification date. A missing date is tracked separately from the local observation time. Repeated reads of the same pair add nothing.

### Mozambique · INTIC cloud providers

Configure the provider's complete legal name under a private alias in [Core](https://github.com/yellow444/govapi-core/blob/main/docs/countries/mz/INTIC_CLOUD.md). Use one archive per provider.

```sh
python bell.py --db /private/cloud.sqlite --public-case mz --reference my-provider --organization office --environment prod --output /private/cloud.json
```

Bell saves the first successful read and compares every category and location pair with the last observation. A change or a return to an earlier set creates a new entry. A new edition with the same rows adds nothing. The September 2026 register has no location column. A failed read leaves the last observation intact.

### Guinea-Bissau · DGCP procurement

Configure a process alias in [Core](https://github.com/yellow444/govapi-core/blob/main/docs/countries/gw/README.md#dgcp-procurement-registers). Each check reads both 2025 PDFs. Keep one archive per process.

```sh
python bell.py --db /private/tender.sqlite --public-case gw --reference my-tender --organization office --environment prod --output /private/tender.json
```

The first successful check records a baseline. Repeat it to compare the award, supplier digest, dates and contract details. A failed read leaves the last observation intact. A contract missing from the annual register has unknown status outside that report.

### Cameroon · ARMP tender publications

Configure the full tender number, buyer and subject under a local alias in [Core](https://github.com/yellow444/govapi-core/blob/main/docs/countries/cm/README.md#local-check). Use a separate database per tender.

```sh
python bell.py --db /private/tender.sqlite --public-case cm --reference my-tender --organization office --environment prod --output /private/tender.json
```

The first successful read records a baseline. Repeat the command to track new award decisions and changes to the supplier, corrected total in FCFA and publication date. A missing decision or failed check preserves the last valid snapshot. Load the export with Core's `--bell-feed` and read `/api/bell-archive?country=cm&reference=my-tender`.

### South Sudan · PPDAA provider registrations

Map a local `ss` alias in Core to an exact number such as `PPDAA/LC1-001`. Run the public case check
with that alias in `prod`. Bell tracks status, name, category, eligibility ceiling and validity date.
Core checks the [active](https://tenderportal.ppdaa.gov.ss/active-providers) and
[suspended](https://tenderportal.ppdaa.gov.ss/suspended-providers) lists. `Unlisted` means neither
list contained the number. Failed checks preserve the previous observation.

### South Sudan · PPDAA tender notices

Use the same public case command below with a Core alias mapped to `bid|492|SS-MGCSW-580060-GO-RFQ`. The first observation records procurement type, method, procuring entity, stage, list deadline, detail date, any recognized PDF deadline and PDF SHA-256. Repeat the check with the same database to detect changes to those fields, closure, deadline changes or replacement documents. Core compares the PDF time with the list and its date with the detail page. Older records may lack the procurement details or PDF deadline. Their first appearance can reflect a reader upgrade.

### South Sudan · PPDAA contract awards

Configure the contract ID and bid number (`484|SS-MWRI-556003-GO-RFB`) under a local alias in [Core](https://github.com/yellow444/govapi-core/blob/main/docs/countries/ss/README.md#local-check). Use a separate database per contract.

```sh
python bell.py --db /private/contract.sqlite --public-case ss --reference my-contract --organization office --environment prod --output /private/contract.json
```

The first successful read records a baseline. Repeat the command to track changes to the status, provider, amount, currency, award date and signing date. A failed identity check or incomplete page leaves the previous observation intact. Start Core with `--bell-feed /private/contract.json` after the first export. Request `/api/bell-archive?country=ss&reference=my-contract` to see the old and new values for each changed field.
