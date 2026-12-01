# Use Bell for one organization

Steps 1 to 4 import a synthetic notification export locally into SQLite and write a JSON feed. Step 5 reads the delivery status of an existing Notify message through Core.

## 1. Prepare a separate archive

Use Python 3.11 or later. From a clean Bell clone, run in PowerShell:

```powershell
$archive = Join-Path ([System.IO.Path]::GetTempPath()) ('govapi-bell-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $archive | Out-Null
$db = Join-Path $archive 'demo.sqlite'
$feed = Join-Path $archive 'feed.json'
```

Use one database per country, organization, and environment. The sample uses `ru`, `ORG-DEMO`, and `demo`. Keep actual organization exports and working databases outside Git.

## 2. Import an authorized export

Run from the Bell directory:

```powershell
python .\bell.py --db $db --input .\demo.ru.json --output $feed
python .\bell.py --db $db --input .\demo.ru.json --output $feed
$result = Get-Content $feed -Raw | ConvertFrom-Json
$result | Select-Object country, organization, environment
$result.items | Select-Object id, subject, received_at
```

Expect `Bell: added 2, total 2` on the first run and `Bell: added 0, total 2` on the second. The export should contain `demo-1` and `demo-2`. Bell keeps the first record for an ID in this archive. A later export with the same ID does not update the stored record. A snapshot from another country, organization, or environment is rejected.

For data from an authorized provider, map a stable source message ID to `id`, the source subject to `subject`, and the source timestamp with timezone to `received_at`. Preserve provider provenance in your import records. Use the [version 1 format](README.md#feed-contract). Keep a structured case status separately. A provider may issue a message without changing the status of a case.

## 3. Verify the feed in Core

With Core cloned next to Bell, switch to Core in the same PowerShell window so `$feed` remains available:

```powershell
Set-Location ..\govapi-core
python .\serve.py --plugin .\plugins\ru.json --feed $feed
```

Open <http://127.0.0.1:8765>, select **Russia**, and check that both messages appear under **Notifications**. Core accepts synthetic feeds with `environment: "demo"`. For a production-like archive, consume the local export in a separately authorized workflow. Do not label real data as synthetic to load it into the demo.

## 4. Confirm the source before automating retrieval

For a future official adapter, obtain the operator's permission for this organization and role. Check whether the provider distinguishes listing metadata, downloading a message, and acknowledging receipt. Confirm the effect of each action and use the approved TEST environment before implementing any network collection. Bell's local import has no effect on the source mailbox.

**Acceptance:** one clean archive, two stable message IDs, zero new records on repeat, and a feed visible only in the matching Core demo. An archive-context error means you should select the correct database or create an isolated one.

## 5. Observe a Notify delivery

1. Select one authorized Notify service and an existing, queryable message within the service's retention period. Both providers use a test key on the regular service host for integration tests. Their smoke-test recipients return a placeholder ID that cannot be queried. [GOV.UK Notify testing](https://github.com/alphagov/notifications-tech-docs/blob/main/source/documentation/_testing.md) · [GC Notify testing](https://documentation.notification.canada.ca/en/testing.html)
2. Configure Core with the appropriate manifest (`gb.json` or `ca.json`), service key and a local reference alias such as `delivery-check`. Keep this alias attached to the same message for the lifetime of the archive. Store the provider's notification ID in Core's local status configuration outside both repositories. Start Core and keep it running. [Core status configuration](https://github.com/yellow444/govapi-core/blob/main/README.md)
3. From the Bell directory, run the following PowerShell commands. Choose a short local organization alias. Use `test` for messages produced with a test key and `prod` for an authorized live workflow. Match these settings to the service configured in Core.

```powershell
$country = 'gb' # Use 'ca' for GC Notify.
$org = 'my-team'
$environment = 'test'
$directory = Join-Path $env:LOCALAPPDATA 'GovAPI/Bell'
New-Item -ItemType Directory -Path $directory -Force | Out-Null
$db = Join-Path $directory "$country-$org-$environment.sqlite"
python .\bell.py --db $db --notify $country --reference delivery-check --organization $org --environment $environment --output -
python .\bell.py --db $db --read --output -
```

4. Run the observation command again when you want an update. Bell asks Core on `127.0.0.1:8765` to read the status. Pass `--core-port` if you run Core on a different port. Core uses the provider's read operation. Bell stores the local alias, delivery state and the UTC time it first saw that state. The provider ID, recipient, contents and credentials stay out of the Bell feed. [GOV.UK Notify message lookup](https://github.com/alphagov/notifications-tech-docs/blob/main/openapi/GET_data_for_message.json) · [GC Notify message lookup](https://documentation.notification.canada.ca/en/status.html)

For example, observing `sending` twice and then `delivered` creates two records. These are local observations of message delivery. The archive cannot reconstruct transitions between checks. A filing decision or a webhook requires a separate source.

## 6. Archive dated provider events

Connect the provider in Core and choose the local alias of an existing record. France exposes dossier milestones through its normal service (`prod`). Czech ISDS and Finnish Suomi.fi expose outbound events through their test environments (`test`). For Slovakia set `--provider-events sk --environment test` with a FIX-bound gateway and an alias for the matching delivery notice. Bell uses the source's timestamp with its timezone. Export each country, organization and environment to a separate local path outside both checkouts.

```powershell
python bell.py --db C:/govapi-local/cz.sqlite --provider-events cz --reference pilot-message --organization pilot --environment test --output C:/govapi-local/cz.json
```

Run the command again to pick up newly reported events. Bell stores each combination of alias, event label and provider timestamp once. The timestamp comes from the source event. On a provider error, the previous export stays available. Start Core with `--bell-feed C:/govapi-local/cz.json` in addition to its existing arguments. Read the matching events through **Notifications** or the bot tool `list_notifications`. Keep the same local alias bound to the same record for the lifetime of an archive. [Core setup](https://github.com/yellow444/govapi-core/blob/main/README.md#archive-dated-provider-events)

Slovenian taxpayers can use `--provider-events si --environment test` for a dated reply from eDavki beta. [FURS operator guide](https://github.com/yellow444/govapi-core/blob/main/docs/countries/si/README.md)

**Uzbekistan crypto-exchange licence.** Run `--public-case uz --reference my-exchange --environment prod` with one organization and its configured Core alias. Compare the order date and licence issue date with the same NAPP row. A repeat import of that reissue keeps the first observation time. [Uzbekistan guide](https://github.com/yellow444/govapi-core/blob/main/docs/countries/uz/README.md)

**Kuwait e-money provider.** Run `--public-case kw --reference my-provider --environment prod` for the legal entity configured in Core. Bell records when your organization first sees each Small or Large class. CBK’s card carries no decision date. Keep the company’s own decision and evidence of private delivery locally. [Kuwait guide](https://github.com/yellow444/govapi-core/blob/main/docs/countries/kw/README.md)

**Liechtenstein trustee-company licence changes.** Use `--public-case li`, `--environment prod`, one organization and the Core alias for one change in a saved FMA quarterly report. Repeat the poll against the same database to preserve the original `observed_at`. When reopening the feed, Core checks the original PDF, company selection, printed change date and report date. Use a separate archive for another change or report. [Liechtenstein guide](https://github.com/yellow444/govapi-core/blob/main/docs/countries/li/README.md)

**Procurement evidence and insurance licence terms.** Use `--public-case bt` for a Ministry letter accepting a supplier’s bid, `--public-case xk` for a single-supplier entry in the annual PPRC award archive or `--public-case vc` for an insurer’s annual FSA licence. Supply `--environment prod`, one organization and the corresponding Core alias. A second poll of the same evidence adds zero. Kosovo exposes the award date, Bhutan the letter date, and Saint Vincent and the Grenadines the published licence period. Each archive has its own first-observation timestamp. [Bhutan](https://github.com/yellow444/govapi-core/blob/main/docs/countries/bt/MOIT_ACCEPTANCE.md) · [Kosovo](https://github.com/yellow444/govapi-core/blob/main/docs/countries/xk/README.md) · [Saint Vincent and the Grenadines](https://github.com/yellow444/govapi-core/blob/main/docs/countries/vc/README.md)

**Public company records.** Use `--public-case pg` for the live IPA company register, `--public-case sb` for a saved Company Haus result or `--public-case to` for the Revenue CT listing. Supply a fixed local alias, a single organization and `--environment prod`. Compare the stored UTC observation time on repeat. Registration and CT commencement dates belong to their respective source records. [Papua New Guinea](https://github.com/yellow444/govapi-core/blob/main/docs/countries/pg/README.md) · [Solomon Islands](https://github.com/yellow444/govapi-core/blob/main/docs/countries/sb/README.md) · [Tonga](https://github.com/yellow444/govapi-core/blob/main/docs/countries/to/README.md)

**Public award or registration.** Use `--public-case mo` or `--public-case la`, your fixed alias, `--environment prod` and one organization’s database. Repeat the same read. In Macao the decision date belongs to DSAL. In Lao PDR the association between the two printed registration dates and the original is verified independently of the UTC observation. [Macao](https://github.com/yellow444/govapi-core/blob/main/docs/countries/mo/README.md) · [Lao PDR](https://github.com/yellow444/govapi-core/blob/main/docs/countries/la/README.md)

For the Democratic Republic of the Congo, run `--provider-events cd --environment test --reference my-edef-test` with your organization's private database and feed after Core confirms the e-DEF sale. A repeat poll preserves the first local observation time. [DGI e-DEF walkthrough](https://github.com/yellow444/govapi-core/blob/main/docs/countries/cd/README.md)

**Sandbox fiscal receipts.** In Benin use `--provider-events bj --environment test --reference my-emecef-test` after the separate DGI confirmation. In Samoa and Vanuatu use `--provider-events ws` or `--provider-events vu` with the configured receipt alias, the test environment and separate database and export paths. Restart Core with the original private configuration and matching feed. [Benin](https://github.com/yellow444/govapi-core/blob/main/docs/countries/bj/README.md) · [Samoa](https://github.com/yellow444/govapi-core/blob/main/docs/countries/ws/README.md) · [Vanuatu](https://github.com/yellow444/govapi-core/blob/main/docs/countries/vu/README.md)

**Portuguese FE-AP supplier.** Start Core with the original private preproduction journal. Run `python bell.py --provider-events pt --reference my-feap-test --organization local-office --environment test --core-port 8765 --db PRIVATE_DB --output PRIVATE_FEED`. First poll the upload monitor. To archive a business status, the operator supplies the matching original supplier queue listing and message. Bell then preserves the message’s issue date and its own first observation. Repeat the poll to confirm the count holds. [Portuguese operator guide](https://github.com/yellow444/govapi-core/blob/main/docs/countries/pt/README.md)

Use a separate archive for each organization and case. A Greek development ERP user can select `--provider-events gr --reference my-mydata-test --environment test`. A Philippine certification taxpayer can select `--provider-events ph --reference my-eis-invoice --environment test` for the original invoice outcome. For an ECAS certificate in the UAE, select `--public-case ae --reference my-product --environment prod`. [Greece](https://github.com/yellow444/govapi-core/blob/main/docs/countries/gr/README.md) · [Philippines](https://github.com/yellow444/govapi-core/blob/main/docs/countries/ph/EIS_CERTIFICATION.md) · [United Arab Emirates](https://github.com/yellow444/govapi-core/blob/main/docs/countries/ae/README.md)

For Niger, use `--provider-events ne --reference my-sale --organization local-office --environment test` with the database, output and Core port for that organization. Core checks the device exchange and independent print evidence. Use `demo` for the published example or `prod` for the organization's own authorized receipt. Poll twice and compare the device-local time with the first UTC observation. [Niger guide](https://github.com/yellow444/govapi-core/blob/main/docs/countries/ne/README.md)

## 7. Import a response your organization already received

Start with the original receipt or webhook body and the expected source record from your own system. Choose a neutral local alias and the guide for the specific provider. Each guide gives the exact mapping fields and states what the exported timestamp means.

- [Netherlands · case status notifications](https://github.com/yellow444/govapi-core/blob/main/docs/countries/nl/README.md#import-a-municipal-case-notification)
- [Albania and Montenegro · signed invoice registration](FISCAL_RECEIPTS.md)
- [Panama · PAC authorization](https://github.com/yellow444/govapi-core/blob/main/docs/countries/pa/README.md)
- [Ireland · customs intake](https://github.com/yellow444/govapi-core/blob/main/docs/countries/ie/README.md) and [Iceland · document references](https://github.com/yellow444/govapi-core/blob/main/docs/countries/is/README.md)
- [Mauritius · fiscalisation](https://github.com/yellow444/govapi-core/blob/main/docs/countries/mu/README.md) and [Singapore · government invoice tracking](https://github.com/yellow444/govapi-core/blob/main/docs/countries/sg/README.md)
- [Pakistan · FBR sandbox invoice-number response](https://github.com/yellow444/govapi-core/blob/main/docs/countries/pk/README.md) and [Jordan · JoFotara invoice response](https://github.com/yellow444/govapi-core/blob/main/docs/countries/jo/README.md)
- Côte d’Ivoire matches one DGI sales certification to the seller, reference and QR verification identifier on the issued invoice. [FNE TEST receipt guide](https://github.com/yellow444/govapi-core/blob/main/docs/countries/ci/README.md)
- [Nepal · CBMS sale reporting outcome](https://github.com/yellow444/govapi-core/blob/main/docs/countries/np/README.md) from a matched request and response, with the environment declared by the billing operator.

## 8. Archive a Polish TEST receipt

In the Poland plugin, copy the local alias of an acknowledged synthetic FA(3). Keep Core running and use `--ksef-receipt --environment test` in Bell. The archive records when GovAPI matched the source invoice to its UPO. Each local alias produces one notification even if the command runs again. Load the exported file in Core with `--bell-feed` for the Poland view and read-only MCP clients. [Commands for Core and Bell](https://github.com/yellow444/govapi-core/blob/main/docs/countries/pl/KSEF_TEST.md#run-the-pilot)

### Observe an invoice as its buyer

With the buyer authorized and its invoice mapped to a local alias in Core, run:

```sh
python bell.py --provider-events pl --reference my-buyer --organization my-office --environment test --db pl-buyer.sqlite --output pl-buyer.json
```

Bell records when it first observed Core retrieve the matching invoice XML as the buyer. The entry contains the local alias and observation time in UTC. Repeating the command preserves that time. Use a separate database for each buyer invoice and keep the feed and its binding local. The sender's UPO uses the separate command above.

## Observe a public case

Use `--public-case au|dk|ee|nz` to record the first observation of each distinct published status under a fixed local alias. The command reads one case through local Core, using `--environment prod`. To collect another observation, run the same command again. The local observation timestamp remains the same when the same status reappears. [Operator guide](https://github.com/yellow444/govapi-core/blob/main/docs/PUBLIC_STATUS_OBSERVATIONS.md)

## Watch a Latvian construction case

Map a specific public BIS case number to a local alias in Core. Use `--public-case lv --reference my-project --organization my-office --environment prod` when running Bell. After the first observation, running the same import again preserves the original timestamp. [End-to-end steps](https://github.com/yellow444/govapi-core/blob/v0.9.0/docs/countries/lv/README.md)

## Procurement and delivery records

To follow a published procurement decision for one supplier in the Dominican Republic, Uruguay or Zambia, save the official OCDS release package locally. Configure the country, process, award and supplier identifiers as shown in the country guide. Run `receipt_snapshot.py` and import its output into the single-organization archive with `bell.py`. Core and MCP then return the award date and local alias. One award can name several suppliers. [Dominican Republic](https://github.com/yellow444/govapi-core/blob/v0.8.0/docs/countries/do/README.md) · [Uruguay](https://github.com/yellow444/govapi-core/blob/v0.8.0/docs/countries/uy/README.md) · [Zambia](https://github.com/yellow444/govapi-core/blob/v0.8.0/docs/countries/zm/README.md)

For Ukraine, use `python bell.py --provider-events ua --reference my-complaint --organization pilot-office --environment prod --db "<archive.sqlite>" --output "<feed.json>"` while Core serves the local case mapping. Bell binds the alias to the original published tender or award complaint and archives only dated milestones. In Sweden, the corresponding `--provider-events se` workflow records the first local observation of a TEST mail distribution status. Spain imports a saved FACe supplier inquiry. Austria imports a signed confirmation of ERV delivery. [Ukraine](https://github.com/yellow444/govapi-core/blob/v0.7.0/docs/countries/ua/README.md) · [Sweden](https://github.com/yellow444/govapi-core/blob/v0.7.0/docs/countries/se/README.md) · [Spain](https://github.com/yellow444/govapi-core/blob/v0.7.0/docs/countries/es/README.md) · [Austria](https://github.com/yellow444/govapi-core/blob/v0.7.0/docs/countries/at/README.md)

For an Israeli XPLAN case, use `--public-case il` with a fixed local alias. The time is the first local observation of the published stage. [Israel walkthrough](https://github.com/yellow444/govapi-core/blob/v0.10.0/docs/countries/il/README.md)

For a Philippine GPPB opinion or PCC decision, use a fixed local alias with `--public-case ph`. Bell returns its observation time. The status reader also returns the date on the PCC decision. [Philippines walkthrough](https://github.com/yellow444/govapi-core/blob/v0.10.0/docs/countries/ph/README.md)

For North Macedonia, `--public-case mk` observes a contract in the annual Bureau file selected by the local alias. The archive records when your organization first saw the entry. Core returns the contract and Bureau dispatch dates separately. [Bureau file guide](https://github.com/yellow444/govapi-core/blob/v0.11.0/docs/countries/mk/README.md)

## Tanzania procurement appeals

To follow one published PPAA decision, start Core with the Tanzania plugin and a fixed local alias. Run `python bell.py --public-case tz --reference my-appeal --organization local-office --environment prod --db "<archive>" --output "<feed>"`. Bell records when your organization first finds the selected original document in the authority's annual register. Use that same alias in Core or MCP to read the observation. [Tanzania setup and evidence](https://github.com/yellow444/govapi-core/blob/main/docs/countries/tz/README.md)


## Cambodian investment certificate verification

Use a local Core alias that identifies the CDC certificate and the saved Verify.gov.kh response. With Core running, poll once for the organization and repeat to check deduplication.

```sh
python bell.py --public-case kh --environment prod --organization office --reference my-certificate --core-port 8765 --db /private/qip.sqlite --output /private/qip-feed.json
```

Bell records when the organization first observed the result in that saved pair. The checked example is CDC’s public specimen. The separate issued-certificate label has synthetic coverage and awaits a check by an authorized holder. Keep the original PDF, web archive and verification link on the operator’s machine. For a refreshed capture, use a separate alias and archive. [Core setup and evidence](https://github.com/yellow444/govapi-core/blob/main/docs/countries/kh/CDC_QIP.md)

## CARICOM MDEX TEST voyage receipts

A voyage operator can record the first local reading of one TEST arrival-manifest receipt for Dominica (`dm`), Grenada (`gd`) or Saint Lucia (`lc`). Core must already hold a submission receipt that matches the local operator and issued notice. The operator’s MDEX key and original notice stay with Core. [Core setup](https://github.com/yellow444/govapi-core/blob/main/docs/countries/dm/CARICOM_MDEX.md) · [MDEX API documentation](https://api.carimdex.org/docs/)

1. In Core, choose the voyage destination and check `my-mdex-test`. A prepared voyage, an issued notice with an uncertain upload, or an unmatched receipt produces no Bell event.
2. Run the command below with the same destination. Use a private database and export for this voyage. Running it again preserves the first observation time and adds zero messages.

   ```bash
   python bell.py --mdex dm --reference my-mdex-test --organization local-office --environment test --db /private/voyage.sqlite --output /private/voyage-feed.json
   ```

3. Restart Core with its original TEST journal and `--bell-feed /private/voyage-feed.json`. Read `list_notifications(country="dm", reference="my-mdex-test")`. The receipt's processing outcome is `SUCCESS`, `INCOMPLETE` or `FAILED`. The separate boolean `receipt_email_successful` records the provider’s email operation. Evidence that someone received or opened an email requires the recipient’s own mailbox.

Each export identifies the `caricom-mdex` service. Keep national public-record observations and other voyages in their own archives. `--read` can reopen the Bell database without connecting to Core. An enrolled operator can compare a real TEST receipt with its original notice and controlled mailbox. Automated integration tests use a local transport replay.

## Andorra Ombudsman complaints

For one existing applicant complaint, choose the 2022 report, the 2023 report, or both in Core. Bell records each selected edition once. With both reports present on the first poll, both observations share the local read time. The report year identifies the source period. Keep each complaint in its own archive. [Set up the complaint reader](https://github.com/yellow444/govapi-core/blob/main/docs/countries/ad/OMBUDSMAN.md)

```bash
python bell.py --public-case ad --reference my-complaint --organization local-office --environment prod --db /private/complaint.sqlite --output /private/complaint-feed.json
```

Add the second edition to the same dossier alias to retain the first observation and append that year's result. Restart Core with the same mapping and `--bell-feed /private/complaint-feed.json`. Read `list_notifications(country="ad", reference="my-complaint")` for the outcome, report year and local observation time. For individual notice delivery, consult the complainant's correspondence.

## Senegal procurement appeals

A team following a procurement appeal can read the original ARCOP decision PDF in Core and record the first successful check in Bell. Configure a separate local alias and archive for each decision. Keep the document, claimant and case references outside Git. [Senegal guide](https://github.com/yellow444/govapi-core/blob/main/docs/countries/sn/README.md#follow-a-suppliers-procurement-appeal)

```sh
python bell.py --public-case sn --reference my-appeal --organization my-office --environment prod --core-port 8765 --db /private/appeal.sqlite --output /private/appeal-feed.json
```

With the same configuration, a second poll adds zero events. Restart Core with the same local mapping and `--bell-feed /private/appeal-feed.json`. Read `list_notifications(country="sn", reference="my-appeal")`. The filing receipt date and decision date come from the PDF. The separate UTC observation time records when Bell first saw the ruling. Proof that the claimant received a notice requires a delivery record.

## Belarus taxpayer registration

Configure Core’s Belarus profile with the organization’s numeric UNP, full registered name and registration date. Store the mapping outside Git. Run Bell for one organization with its own local database and export.

```sh
python bell.py --public-case by --reference my-company --organization office --environment prod --core-port 8765 --db ../local/by.db --output ../local/by-feed.json
```

Rechecking the same active registration keeps one observation. In Core or MCP, `registration_date` comes from the MNS register and `observed_at` records when Bell first saw the status. The ministry documents invoice receipts and goods-traceability acknowledgements under separate participant services. [Belarus guide](https://github.com/yellow444/govapi-core/blob/main/docs/countries/by/README.md)

For a retained SPT import acknowledgement, choose `--provider-events by`, the receipt’s local alias and its declared environment, using a separate database. A `specimen` archive records the ministry’s published example. The printed local receipt time and Bell’s first observation time remain distinct. [SPT setup](https://github.com/yellow444/govapi-core/blob/main/docs/countries/by/SPT_IMPORT.md#record-a-first-observation-for-one-organization)


## Iran · Invoice processing inquiry

An issuer can archive the first local reading of one retained v2 invoice processing result. Start Core with the Iran manifest, the private response files and the original alias. Use the same environment declaration in Bell.

```sh
python bell.py --provider-events ir --reference my-invoice --environment specimen --organization office --core-port 8765 --db /private/ir.sqlite --output /private/ir-feed.json
```

The published by-reference example records a processing rejection that matches the original POST acknowledgement. Bell adds one observation, then zero on repeat. Use a separate archive for each invoice. Select `test` or `prod` only for an operator’s response obtained in that environment. The first-observed timestamp is local. For invoice reactions, configure a lifecycle alias. Bell records the first time this organization sees each distinct state. Repeated polls retain the original time. Core reports the Article 6 field separately. Use separate archives for processing, retained lifecycle and authenticated lifecycle evidence. The two ministry examples report approval. A synthetic change from awaiting reaction to approved exercises the two-observation history. [Invoice lifecycle guide](https://github.com/yellow444/govapi-core/blob/main/docs/countries/ir/INVOICE_LIFECYCLE.md)

For an authenticated production inquiry, configure the live alias in Core. Use the same command with `--environment prod`. The first accepted result fixes the archive's `environment_source`. A direct response from the production API records `provider-endpoint`. A retained response records `operator-declared`. A repeat check of the same invoice through the other route keeps the original source and time. Older archives report `operator-declared` when reopened. [Authenticated inquiry setup](https://github.com/yellow444/govapi-core/blob/main/docs/countries/ir/LIVE_INQUIRY.md)

## Keep a national domain dispute observation

Use the same country, local case alias and organization for each synchronization. The supported additional country codes are `fm`, `pw`, `so`, `tj`, `tm`, `tv` and `ve`. Each national guide names the outcomes that its source supports. Configure the original case number, domain and complainant in Core. Pass only the alias to Bell. A dedicated SQLite file retains the first observation. Core reads the exported archive offline when reopened with the same case mapping. [Setup and national guides](https://github.com/yellow444/govapi-core/blob/main/docs/countries/WIPO_DOMAIN_CASES.md)

## Sierra Leone signed contracts

Read a configured NPPA contract with `--public-case sl --reference my-award --organization my-office --environment prod`. Use a dedicated local SQLite file and export. Reopening the exported result in Core preserves the first observation and the published signature date. A supplier’s bid acknowledgement and primary-email notices belong to the separate Salone eGP filing process. [Setup](https://github.com/yellow444/govapi-core/blob/main/docs/countries/sl/README.md)
