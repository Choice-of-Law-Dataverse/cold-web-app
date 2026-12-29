# Changelog

## [1.15.0](https://github.com/Choice-of-Law-Dataverse/cold-web-app/compare/frontend-v1.14.0...frontend-v1.15.0) (2026-12-29)


### Features

* **case-analyzer:** fill missing court decision summaries with AI and label them as unreviewed ([#618](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/618)) ([7193351](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/71933512824cda3ae70b8f9153609f4068b50fc4))
* **search:** rank results by relevance and understand typos and synonyms ([#620](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/620)) ([e3a8547](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/e3a8547f49eb82633f4688849698dfec0a2579ff))


### Bug Fixes

* prevent duplicate court decisions and keep jurisdiction names whole in search ([#617](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/617)) ([d3fa6b4](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/d3fa6b44332854e613360b7b6517e7ccd2428818))

## [1.14.0](https://github.com/Choice-of-Law-Dataverse/cold-web-app/compare/frontend-v1.13.0...frontend-v1.14.0) (2026-12-28)


### Features

* **suggestions:** save themes on approval and report what was not saved ([#615](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/615)) ([ba579f6](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/ba579f677ea9e0c1df262f5650cf303d4f89f188))


### Bug Fixes

* **case-analyzer:** show moderators exactly what approving an analysis publishes ([#614](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/614)) ([050d1e0](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/050d1e05fbca0970f50c0d3bf7a7567b2491ff3a))
* **jurisdiction-comparison:** leave questions nobody answered out of the match score ([#613](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/613)) ([a48a200](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/a48a2001391adca2dca261e040d8be6a8d8cccba))

## [1.13.0](https://github.com/Choice-of-Law-Dataverse/cold-web-app/compare/frontend-v1.12.0...frontend-v1.13.0) (2026-12-28)


### Features

* **entities:** link records to NocoDB for moderators ([#612](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/612)) ([294f199](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/294f1996b8dfab0174b0ec03949d2fff77f086a2))


### Bug Fixes

* **case-analyzer:** keep submitted analyses from being changed or approved twice ([#610](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/610)) ([aa503e8](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/aa503e873eacabeebafa60daa14a0426004cf586))

## [1.12.0](https://github.com/Choice-of-Law-Dataverse/cold-web-app/compare/frontend-v1.11.0...frontend-v1.12.0) (2026-12-27)


### Features

* **case-analyzer:** use Jev for closed-set decisions and faster choice-of-law extraction ([#569](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/569)) ([8080a05](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/8080a05e2e6e7d595aab667437759dbe77781f4d))

## [1.11.0](https://github.com/Choice-of-Law-Dataverse/cold-web-app/compare/frontend-v1.10.0...frontend-v1.11.0) (2026-12-27)


### Features

* **case-analyzer:** choose what to accept when moderating an analysis ([#607](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/607)) ([0b98ee3](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/0b98ee3cf1555f2caffb01527ef9cf9ec485be3c))
* **case-analyzer:** update existing court decisions during moderation ([#605](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/605)) ([aa67098](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/aa67098c5df51025cae27183ba3af036ca40ef2e))


### Bug Fixes

* **case-analyzer:** accept only the PDF itself in uploads ([#606](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/606)) ([fd322c9](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/fd322c910bb951c871923e6e5c2cd2bd2e40475e))
* **entities:** open PDFs over 5 MB ([#603](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/603)) ([0c7218d](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/0c7218d40f7476975f96949e1efe6b7a704e449a))

## [1.10.0](https://github.com/Choice-of-Law-Dataverse/cold-web-app/compare/frontend-v1.9.1...frontend-v1.10.0) (2026-12-27)


### Features

* **agents:** let assistants read the glossary and methodology and find every entry type ([#601](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/601)) ([586a417](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/586a4173425531c73dac6e75fea5bf079b1716d5))
* **entities:** lead records with their findings and keep readers' place in lists ([#598](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/598)) ([3c9647c](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/3c9647c3b2627ea9b420b5e96951b3254470339a))


### Bug Fixes

* **case-analyzer:** save the decision date instead of the submission time ([#599](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/599)) ([ce0686d](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/ce0686d947f9108829d360343f8e8771932d4a89))

## [1.9.1](https://github.com/Choice-of-Law-Dataverse/cold-web-app/compare/frontend-v1.9.0...frontend-v1.9.1) (2026-12-26)


### Bug Fixes

* tighten type and lint checks and fix the bugs they exposed ([#592](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/592)) ([0cdb2be](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/0cdb2bee23a22927727bfd34e294640f2651cb92))

## [1.9.0](https://github.com/Choice-of-Law-Dataverse/cold-web-app/compare/frontend-v1.8.0...frontend-v1.9.0) (2026-12-25)


### Features

* **agents:** add an MCP server, Markdown pages and a skills index ([#590](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/590)) ([908ea7e](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/908ea7ece9c279b576e835ed3dd733a85dcbba09))


### Bug Fixes

* **ai:** remove the unused query classifier endpoint ([#588](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/588)) ([436d4c1](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/436d4c15ed9a30c5ffbf6feb4d0f0f8bec87e657))

## [1.8.0](https://github.com/Choice-of-Law-Dataverse/cold-web-app/compare/frontend-v1.7.0...frontend-v1.8.0) (2026-11-03)


### Features

* **agents:** expose CoLD actions through WebMCP ([#586](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/586)) ([8d41bca](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/8d41bca9fcb9a869d11b800e53aa20b2665ad1f9))


### Bug Fixes

* **ui:** show flags on related jurisdiction links ([#584](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/584)) ([85a8efb](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/85a8efba2f574e175ab4e701b9bf8105ff17badc))

## [1.7.0](https://github.com/Choice-of-Law-Dataverse/cold-web-app/compare/frontend-v1.6.1...frontend-v1.7.0) (2026-10-25)


### Features

* **ui:** morph clicked cards and rows into their destinations ([#582](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/582)) ([f650496](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/f65049664bb3263053bc5807d7afb96decde101d))

## [1.6.1](https://github.com/Choice-of-Law-Dataverse/cold-web-app/compare/frontend-v1.6.0...frontend-v1.6.1) (2026-10-25)


### Bug Fixes

* **entities:** export the listed rows as JSON on entity list pages ([#580](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/580)) ([1d5e358](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/1d5e358b945fe47d847283d2a2a7502b73a1b63a))

## [1.6.0](https://github.com/Choice-of-Law-Dataverse/cold-web-app/compare/frontend-v1.5.0...frontend-v1.6.0) (2026-10-24)


### Features

* **suggestions:** send instrument edits, show submit errors, keep analyzer edits ([#574](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/574)) ([c4ed3a2](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/c4ed3a2ade72cd81423c8bfcc1614464a80ae561))


### Bug Fixes

* guard moderation decisions and stop masking database errors ([#573](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/573)) ([46ed3fa](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/46ed3faa6cc94f2b7e7fe7608c24b661e5f92c83))

## [1.5.0](https://github.com/Choice-of-Law-Dataverse/cold-web-app/compare/frontend-v1.4.1...frontend-v1.5.0) (2026-10-06)


### Features

* add section on Large Language Models in legal analysis ([#570](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/570)) ([42ab7b0](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/42ab7b03974f9cbb6580dc5d1f256de9fa516727))
* revise team member details and external links ([#571](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/571)) ([c2f88dc](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/c2f88dce27a8f985df2735204125a70690f2baab))


### Bug Fixes

* **seo:** tighten indexability rules ([#553](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/553)) ([96e61e9](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/96e61e97a3956cf12e2ccdc357c8275f8ff11efd))

## [1.4.1](https://github.com/Choice-of-Law-Dataverse/cold-web-app/compare/frontend-v1.4.0...frontend-v1.4.1) (2026-09-11)


### Bug Fixes

* **content:** restore open educational resources page content ([#551](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/551)) ([2ed0482](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/2ed048228ccf75cdc5fa6eeb2f9392fb038eb544))

## [1.4.0](https://github.com/Choice-of-Law-Dataverse/cold-web-app/compare/frontend-v1.3.0...frontend-v1.4.0) (2026-09-10)


### Features

* add press entries for CoLD project ([#549](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/549)) ([f508632](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/f50863295fd62381b5f99fde030449254a163a3b))
* revise educational resources to Open Educational Resources ([#545](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/545)) ([af1772a](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/af1772a87777e64feffb0453c7cb787fbb228a70))

## [1.3.0](https://github.com/Choice-of-Law-Dataverse/cold-web-app/compare/frontend-v1.2.0...frontend-v1.3.0) (2026-09-06)


### Features

* **event:** showcase launch event recordings and link from homepage ([#547](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/547)) ([d27b5d1](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/d27b5d104080087c990c332ae6d47ad1e41c5680))

## [1.2.0](https://github.com/Choice-of-Law-Dataverse/cold-web-app/compare/frontend-v1.1.0...frontend-v1.2.0) (2026-09-05)


### Features

* open data page ([#542](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/542)) ([413ee23](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/413ee2336bda9f2cd6781cda91afdc2fbae38e6b))
* reorder and update funding information in supporters.md ([#541](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/541)) ([8c3b1ab](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/8c3b1abbcdc463120fef323ab4c1bb9f6f44b3b6))
* revise team roles and update member information ([#540](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/540)) ([df913f6](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/df913f69d36473fdf31d848dac0555c14ece1ee7))
* update tooltips with revised descriptions and terms ([#543](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/543)) ([0abb361](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/0abb3611be9181d738b16ceb97669f52a20e8a3c))

## [1.1.0](https://github.com/Choice-of-Law-Dataverse/cold-web-app/compare/frontend-v1.0.0...frontend-v1.1.0) (2026-08-23)


### Features

* move technical wiki into main site ([#535](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/535)) ([e803de4](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/e803de4123c03206dd1ae5d8fe9ee519a4a5888d))

## [1.0.0](https://github.com/Choice-of-Law-Dataverse/cold-web-app/compare/frontend-v0.2.16...frontend-v1.0.0) (2026-08-23)


### Features

* 2 column layout for cards, better html semantics ([#264](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/264)) ([6c5acda](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/6c5acda611ff00fde33c38ae9587151893e94f61))
* **a11y:** improve accessibility across components ([#496](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/496)) ([0665939](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/0665939a3c23e84feebee3698aa0e60d8013d0e0))
* add centralized data submission entry page with navigation cards ([#253](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/253)) ([cdf4776](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/cdf4776efa7fb5c5b44d7858fa79f0cc08337c10))
* add cross-compatible agent instructions for CoLD web application development ([#225](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/225)) ([615f05e](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/615f05ed7c02cd1117df11dbbb29e1bf5c340c2b))
* add entity relations generator and HCCH answer drawer ([#447](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/447)) ([4ff9e4b](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/4ff9e4bc403dc3223d070e54d4cae93fd3b5397d))
* add event participant ([#463](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/463)) ([dec4906](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/dec49062c3382640388bfda1fb5ed2fb13fd429b))
* add heartbeats for streaming endpoints ([#393](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/393)) ([e45a7ed](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/e45a7edc9c39afa82e0b9d946d9aa5cedc584542))
* add JSON, Print to header; show BibTeX for literature ([#301](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/301)) ([ac421da](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/ac421da2d7a3f65e52ac9ef13b75c0b3989a3012))
* add jurisdiction comparison support to country report pages ([#315](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/315)) ([845c092](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/845c09206197c8f7718554ec3cc7e6d84b9b2504))
* add Open Science and CC BY-SA badge to landing page ([#302](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/302)) ([a5182c5](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/a5182c5b8de9082bad376d50490fa5e030c413c6))
* add PR workflow with path-filtered checks ([#355](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/355)) ([99a3c66](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/99a3c66b2d16f8afe27ba88a912f4faf273ae36d))
* add R2 storage proxy with S3-compatible presigned URLs for PDF links ([#338](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/338)) ([9b1dc47](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/9b1dc47aa541c54c4edca86b88acf40b93ddab1e))
* add source to suggestion ([#341](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/341)) ([aae439f](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/aae439f6cbaec2997249635e969278a60ce2d597))
* add Vitest and frontend unit tests ([#360](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/360)) ([25862f6](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/25862f6667816d7e1319b6dc550327483e8e7514))
* adjust descriptions, layout, flags for landing page ([#322](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/322)) ([c500248](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/c500248c8576cd7cfe4ca97624629a096e4f25cf))
* answer comparison from landing page to question detail pages ([#324](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/324)) ([6373f0a](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/6373f0a34099d2650af7a141175afd4d856bfd10))
* **api:** add GET alternatives to data fetching endpoints ([#495](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/495)) ([75ce7d5](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/75ce7d53467202fc5aa6329972c11609e15d16a3))
* cached maps data, fade menu options with no data ([#211](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/211)) ([776323e](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/776323e028dc1d79f58e2496ca9ebe8d8638acf6))
* **case-analyzer:** add response chaining, guardrails, and retry ([#438](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/438)) ([10fcced](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/10fccedc2b9dde1a877d016ca67266154f845417))
* comparison section grouping by answers ([#329](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/329)) ([2fa058e](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/2fa058e3350dd9ec797b08f96188c067f0c03d7f))
* **court-decision:** leading cases page + jurisdiction pill fixes ([#474](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/474)) ([0a1bbf2](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/0a1bbf23c698d05ff881d3e60d00d8dfb39b342c))
* display color coded bagdes for internal relations ([#323](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/323)) ([f819d37](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/f819d37781f1837db6caf641c1a20895740fd22c))
* **drawer:** add in-memory back navigation for drawer-to-drawer browsing ([#437](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/437)) ([4413849](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/44138499fc777b32a8d80f7793043961cb85ecc9))
* **drawer:** add jurisdiction header and qa sections to entity drawer ([#433](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/433)) ([d3b012e](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/d3b012eb1ccc17d056065a4f5d5b56e27c32b6c2))
* **drawer:** align header with details page using CardTags ([#434](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/434)) ([72982dc](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/72982dc99a05fd51f57af1ca638c6d76c75af079))
* enable type checking, update ESLint and Prettier configs with @nuxt/eslint, perfectionist, and TailwindCSS plugin ([#241](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/241)) ([b78d1d1](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/b78d1d1280aa159773058196c5b35b9b9fdc92e6))
* **entities:** slim list API + shared frontend components ([#506](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/506)) ([0f39759](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/0f39759d4db1b803000f66108316adc92379e23f))
* entity feedback ([#399](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/399)) ([32fc880](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/32fc880e29f3c374c71b694ea46e15c585e0ef03))
* **entity-link:** show arrow on tap for mobile users ([#440](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/440)) ([7682ca2](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/7682ca247b5a801b80ec214b81cd53343d3ad623))
* **event-page:** add CoLD launch event page at /event/launch ([#445](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/445)) ([ebd1b82](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/ebd1b82f70d082cbdea75e2e75e9b1d0e555023c))
* extract 2-column layout pattern to reusable DetailRow component ([#268](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/268)) ([e55b21d](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/e55b21d1bfce4e5a425b3a0cf4c052552cce0319))
* **frontend:** add accessibility and mobile support improvements ([#415](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/415)) ([4a7eda6](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/4a7eda60817b4b73e8bcefe42151d48b344cd71b))
* **frontend:** add row hover effect to JurisdictionComparisonTable ([#410](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/410)) ([e1c2fd0](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/e1c2fd06f51a5b2b40ff7318144e8b9bea0c7e24))
* **frontend:** add specialist entity page ([#425](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/425)) ([9bee62a](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/9bee62a64d5323b9297b069dfebf6dc4c0655d5f))
* **frontend:** agent discovery via Link headers, api-catalog and robots.txt AI rules ([#525](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/525)) ([90a7273](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/90a7273d8440c9fe2cfa1fd107ec1bf73b9d0e8e))
* **frontend:** cleaner UI (borderless cards, hairline inputs, sans headings) ([#479](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/479)) ([6df4f93](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/6df4f9342fff81859e8102fdde5443008aaf14f0))
* **frontend:** collapse long relations lists and show item count ([#503](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/503)) ([b85c929](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/b85c929784bfff5fd52ccaf54769578c80908720))
* **frontend:** detail header redesign with MetaBand ([#491](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/491)) ([aaf2c68](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/aaf2c685a1877b96d505bc88e212c08a44b3b11e))
* **frontend:** fix the social card and publish agent discovery documents ([#530](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/530)) ([09c6b42](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/09c6b428641723af675a41e1c756084b9da57507))
* **frontend:** implement non-modal entity drawer with responsive layout ([#428](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/428)) ([d3eb0e6](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/d3eb0e6d12c8c30dbe9e72562f5b6091c8713704))
* **frontend:** lazy-load provisions via entity drawer and remove self-fetching components ([#432](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/432)) ([bb707d0](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/bb707d0660df96e7999c619fbeb0a3213c0e6f94))
* **frontend:** search filter schips, footer meta strip, submission disclaimer ([#508](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/508)) ([7e0c249](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/7e0c249c929a12ac01f15f2fc8860c3470ffa7e5))
* group by answers ([#332](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/332)) ([55be09f](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/55be09f51afb1db1c76904dca36dc43893f9ccf9))
* implement draft recovery and moderation enhancements ([#373](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/373)) ([469c72b](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/469c72bc3ab60c25d12499e04ca94191621c8b78))
* integrate AI case analysis workflow from cold-case-analysis with Azure Storage ([#367](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/367)) ([71bc9c9](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/71bc9c9edf20e06fa04b725f417b3827d111f02e))
* integrate Auth0 for backend and frontend authentication ([#343](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/343)) ([281dfd0](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/281dfd08b40977f02407bc9e64b64fcc00999394))
* **international-instrument:** compare HCCH answers to jurisdictions ([#485](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/485)) ([183d909](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/183d9094ccc1f47237ec8fb1fc73a06dba043422))
* **jurisdiction-comparison:** match indicator column and percentage aggregate ([#488](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/488)) ([d9a7ee2](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/d9a7ee21e64ad30ad9eafaf57aec2620206ee237))
* **jurisdiction:** add region to detail subtitle with separators ([#492](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/492)) ([c3705e8](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/c3705e8990e5d13f152a88b61333e3a9bb0f7eee))
* **jurisdiction:** group Q&A comparison by primary theme ([#481](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/481)) ([#489](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/489)) ([c1131fc](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/c1131fc93dca87796bae15565b05350da8117830))
* **layout:** add sticky event banner promoting CoLD launch event ([#446](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/446)) ([0d36780](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/0d367808f60a59fb13923d34bcf1b5f697d7ef70))
* **literature:** render all related literature together with OUP chip badge ([#424](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/424)) ([e4dea50](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/e4dea506d3fa36643c956864e916161d9e4c0eca))
* logfire instrumentation for frontend api ([#350](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/350)) ([440f843](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/440f843525a7568d9442f399cbd518e2e6447e2f))
* **map:** optimize landing page map with UX improvements ([#382](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/382)) ([6e6dc73](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/6e6dc735109f9682b46d025f32dc9c31ce453a42))
* **moderation:** redesign dashboard, BibTeX citations, and security hardening ([#459](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/459)) ([b80f5a9](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/b80f5a911e75ff46f4adaf6504b025488bfe6420))
* move hcch badge to landing page ([#310](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/310)) ([9eac084](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/9eac0843674200fc4d41208828f3bdeea3615d87))
* move into detail row, style adjustments ([#325](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/325)) ([da47b78](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/da47b7808a4e9757f7ab5b8688802ef79d7f1a00))
* move moderation features from backend HTML to frontend with proper API endpoints ([#345](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/345)) ([a101b47](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/a101b47944d644f32437d5d668a56f2981acd741))
* optimize bundle size by removing unused plotly dependency ([#246](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/246)) ([a036366](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/a03636686ca99577048956084682bde9191ecf9f))
* optimize loading of jurisdictions for comparison ([#326](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/326)) ([9460ebb](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/9460ebbfb210efac28b19a7c98654c73a478a27f))
* **region-filter:** fix region filtering and move tabs to dropdown ([#444](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/444)) ([4a66d09](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/4a66d098d1edf79b2d0b30fa12ade8d540845f7a))
* **relations:** auto-render entity relations in DetailDisplay ([#439](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/439)) ([950d362](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/950d362e32a4e178a7dea0c554c13c1a1611397c))
* replace contact prompt with data submission CTA and add visual enhancements to no-results state ([#306](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/306)) ([e012a6f](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/e012a6f804a19749a837992b52aca2264cbfb645))
* replace empty search with suggestions ([#316](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/316)) ([40d1b55](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/40d1b55e95e9c1e3c979cb48cdf0616f8a7ea1d4))
* replace JurisdictionComparisonLink with interactive jurisdiction selector ([#243](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/243)) ([ba41ff2](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/ba41ff20438172ee5e28e0471584dc10e220a490))
* replace NotificationBanner with ContributeBanner for uncovered jurisdictions ([#386](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/386)) ([e6c4877](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/e6c48778fb0fa84522afde9db7837614e5f876a1))
* replace static jurisdiction counts JSON with dynamic API endpoint ([#303](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/303)) ([1efa4b6](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/1efa4b65e4d451ffef997bface42692f3ea8140b))
* revise team.md with updated roles and new members ([#259](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/259)) ([1f5ae7a](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/1f5ae7a530342731a574d5726d4264fb9a1075dc))
* search results for court decisions should be sorted by date ([#318](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/318)) ([2bd5150](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/2bd51503c717afbd2bd0b1544ce67b9a330ec4c5))
* **search:** add arbitral awards and arbitral rules to full-text search ([#427](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/427)) ([8ed8370](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/8ed8370fde4b4acda4751038f91c36b2fbaf128f))
* **search:** add specialized card components for arbitral awards and rules ([#430](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/430)) ([9c3a8e1](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/9c3a8e14c6900725ad319f21b364d901fc02ffb7))
* **search:** return curated search results with proper typing ([#455](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/455)) ([6abfb2d](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/6abfb2defca54ecb72bfd77bac691b517d14ddb9))
* setup plausible analytics ([#222](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/222)) ([dfc045d](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/dfc045d37bb5c388d823c2e497597e2fa0053b96))
* show answer coverage in map ([#308](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/308)) ([d9443a0](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/d9443a0e117734d5d35a251e1969fc7df88b757c))
* show open access logo for literature ([#358](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/358)) ([07e1224](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/07e122449f3f391c235f6edf1bec5c95e73f90d4))
* show pdf in search results for court decision, legislation and instruments ([#265](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/265)) ([def9aff](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/def9aff118f425a8a65e1af9323cb1ea9f5484bb))
* simplify navigation and add footer sitemap with subpages ([#312](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/312)) ([5036a27](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/5036a27929461cdf3ec79578b718d3e643271ef4))
* simplify page/component render with TypeScript, performance improvements, and async-aware reusable SEO component ([#251](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/251)) ([c96c917](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/c96c917b6fbe99a34533cd6df021bde225cd730a))
* simplify questions and answers in country reports ([#309](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/309)) ([049d9a8](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/049d9a88ffd3a1979128e310f9eb5f4a307b7951))
* **specialist:** add specialists listing page ([#487](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/487)) ([bfd6ed7](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/bfd6ed7645fbc2ebce1dabab8eb39a96f12a36fc))
* typed pages ([#377](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/377)) ([ccf62b6](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/ccf62b6adeaf5754cae6a597f2343101fc30aaa7))
* **ui:** add direction-aware page transitions ([#387](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/387)) ([a9755e6](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/a9755e6166f6ee0c8f79aa10be9577eb99318e64))
* **ui:** add sticky navigation with scroll-aware sizing ([#383](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/383)) ([fe119d2](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/fe119d2c8071e61ee71ebb9ea14f5b46c7a3fcab))
* upgrade Nuxt and Tailwind, optimize token usage ([#381](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/381)) ([518d1fe](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/518d1fe3d7501709c9d60565f0120ebcde2a24bd))
* use tanstack query to fetch and cache data ([#199](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/199)) ([4949645](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/49496454881e385684f35c8569e4215001543f08))


### Bug Fixes

* Add "Last Updated" as final field in all search result cards ([#299](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/299)) ([5750679](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/57506793c4cfbd6a663f6363d0be6abbd7c12bc1))
* add production environment to backend workflow for Azure OIDC ([#349](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/349)) ([c436bd2](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/c436bd2e4ba747ea39430d8bcdca5ac493011403))
* allowed origins ([#348](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/348)) ([66d5454](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/66d545470343a7ac06018ca96fd447eb8f63c954))
* answer tooltip ([#403](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/403)) ([4c3ad42](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/4c3ad42214601dd3d82f34c3be193612216cf7ed))
* **auth:** recover from callback errors and hydrate user past CDN cache ([#504](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/504)) ([c229802](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/c22980264507759069e568124b1f04d420355821))
* **case-analyzer:** allow non-auth users to view analyzer page ([#478](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/478)) ([aba3a5a](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/aba3a5a22eabade7d78d0ecef9d21ca156911f6f))
* citation format ([#256](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/256)) ([86e4614](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/86e46143b65c9217ba468c9598d873c33acba6f1))
* **ci:** unblock frontend deploy and stop leaking Auth0 secrets into the public image ([#526](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/526)) ([508c0fd](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/508c0fd2612f5b2c2222cb39f08d7c54154bf258))
* **compatible-label:** use w-fit instead of fixed w-[126px] ([#476](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/476)) ([2fe6fb1](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/2fe6fb19f09f988cd4efa86dc1c9f72fecd1d44f))
* **connect-card:** center subtitle when title is centered ([#473](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/473)) ([1679d5f](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/1679d5fa302e265647fcb73eebcbcba9b78ec1f9))
* consistent spacing ([#331](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/331)) ([3653821](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/36538216787643ccf29150f568ff00d2d8f0b291))
* content nav; feat: contry report row ([#334](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/334)) ([e60bd39](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/e60bd3919e19294e3caff0a4bc197902737437c3))
* correct spelling of "Analyzer" in the Case Analyze link ([4933efa](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/4933efa0baf7c20049e8dd4aa3974cbd16081e02))
* correct spelling of "Analyzer" in the Case Analyze link ([46d949c](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/46d949cfd857e0538b46f54734b3018835a4853d))
* court decison layout for quote and full text ([#266](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/266)) ([a8a04e6](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/a8a04e6ec380bd3f6e26219c5b5ee59edb7e57ff))
* dash answers set ([#392](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/392)) ([50bbff3](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/50bbff3386259f9b19706621f274a55829a59e1f))
* disable multiple selection of jurisdictions, simplify search filters ([#221](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/221)) ([238edcc](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/238edcc33c345ee810194f1232f28c28fbc215a6))
* **entity-drawer:** close drawer on router navigation ([#450](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/450)) ([bbc0f4a](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/bbc0f4ad0b78652b64d5620c737c232f96f046b2))
* **frontend:** correct property names in composables to match api-schema types ([#421](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/421)) ([457a7db](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/457a7dbd30855990ee58a61bbdbb3ebb8bc8e2af))
* **frontend:** eliminate Google Fonts network fetches in Docker builds ([#509](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/509)) ([9cad863](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/9cad863f28a0881df254f1f9e419b2f0c9930444))
* **frontend:** fix logo/photo sizing and remove lightbox on prose images ([#397](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/397)) ([#490](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/490)) ([e325dd5](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/e325dd5380aa97b7cfe5124c093ce54abecfb4c9))
* **frontend:** fix search filter bugs in SearchResultsHeader ([#419](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/419)) ([1e356d3](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/1e356d3fc18ba952a1959d75ae1b41de3167923d))
* **frontend:** handle bare question IDs by routing to Questions table ([#436](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/436)) ([8604c14](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/8604c146d7ab6d6348faa0db33a26e5209aec2d1))
* **frontend:** hide New button inside entity drawer ([#510](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/510)) ([f75869d](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/f75869d436d5f9277578bcb09d728f67c6390401))
* **frontend:** only push new drawers to history when already open ([#522](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/522)) ([c5c1d04](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/c5c1d04b71165c8c23acd1a3edf6106d9fd3fa73))
* **frontend:** prevent page content z-index from overlapping navbar ([#414](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/414)) ([f811300](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/f811300798bd766b320a22372886678fd449e396))
* **frontend:** render jurisdictions relation panel on specialist pages ([#513](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/513)) ([fa44fa7](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/fa44fa795079edc1d8b78f9c226892a9cdb69b23))
* **frontend:** resolve nuxt prepare crash and drawer header polish ([#517](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/517)) ([455b7e0](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/455b7e0314d3172b610a342565a894f7b179ec73))
* **frontend:** wrap footer auth link in ClientOnly to avoid hydration mismatch ([#498](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/498)) ([bdaffe7](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/bdaffe730e1f5dd490b977cd4542938937d120b3))
* hide pdf button if file does not exist ([#220](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/220)) ([cabce95](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/cabce954b044a9f9cb336837f9890cec9a455a54))
* horizontal overflow on mobile landing page and improve card layout symmetry ([#257](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/257)) ([de12aae](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/de12aae48c2352b6550f88fa5b2fda48d633599a))
* implement comprehensive error boundaries to replace manual error handling ([#236](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/236)) ([05a68bb](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/05a68bb19916729b8855c85b90ac2141151c6d1d))
* **international-instrument:** sort HCCH answers by question number ([#471](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/471)) ([f5e58ea](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/f5e58ea7fafa59c05c043c503fd2f0375b85bc09)), closes [#465](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/465)
* jurisdiction comparison edge cases ([#402](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/402)) ([7c8d597](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/7c8d59730a3d8cff01bd3d227a07126ea7da854a))
* jurisdiction name splitting for names containing commas ([#304](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/304)) ([8aa691e](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/8aa691ee46d646f17bc695c7219a2da82e88d943))
* landing page grid ([#258](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/258)) ([0affd1d](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/0affd1d342626e426ee306f46700fc733d3241bb))
* **landing-page:** fetch arbitral counts ([#451](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/451)) ([4ed6eb2](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/4ed6eb268ee74f1bf23addab5ffd4abc98b3b00b))
* make data type filter single-selection ([#298](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/298)) ([839b734](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/839b73476e8d280298d9f90f2784bba41442fd8a))
* make maps draggable ([#216](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/216)) ([7c3d04d](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/7c3d04d0079bcb8f48b1723264d2cb2f2cfcec97))
* navbar style ([#404](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/404)) ([6fb44e8](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/6fb44e825ae1d1c2e5206dc98333b35f1869df5c))
* **navbar:** always render in compact scrolled state ([#483](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/483)) ([16e3900](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/16e390094b7df52afd041630557d63b4607c6e93))
* number card links; feat: add animation for tables and search results ([#263](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/263)) ([8c6d7ea](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/8c6d7eaca83982773236a45eb3c4ded7d26b3ee1))
* **origin:** allow Vercel branch and production URLs in CORS validation ([#475](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/475)) ([8868800](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/8868800f6f251c19cb50cf3b623c752ac46e277a))
* **origin:** allow www variant and additional origin aliases in CORS validation ([#462](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/462)) ([98b4ec3](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/98b4ec3464d1a7775dcf96c3b72321ccdd144b7a))
* popover alignment on form pages ([#255](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/255)) ([a87163e](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/a87163e1a851794a6bbfa60691639225e8196929))
* provide secrets during build ([#347](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/347)) ([5f673ea](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/5f673eaa5bc738e0a3f4a8b06cdb828790276877))
* query specialists for jurisdictions ([#327](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/327)) ([1197269](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/1197269e7a5f8c42388cdf56b73bc735970924fc))
* related literature, related question, related court decisions, related domestic instruments ([#280](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/280)) ([c1dff10](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/c1dff1046ff59e7f6339251d5dc6243642587a65))
* remove external IP service calls for privacy compliance ([#233](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/233)) ([ae3507f](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/ae3507f3c6c164bb5db551209da9c1589cb03e26))
* remove link functionality for Arbitral Rule and Arbitral Award i… ([e5af2eb](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/e5af2eb5c112b5165a98f98be9c30b9c5d2cb236))
* remove link functionality for Arbitral Rule and Arbitral Award in BaseCardHeader ([623b9fd](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/623b9fdb799f655febb1f78274d30b64db108d5c))
* remove show more from leading cases card ([#260](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/260)) ([df6f198](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/df6f1986402cce2a88537fb2ce330434f237e2ce))
* render pages server-side and rebuild the SEO surface ([#529](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/529)) ([8ed31e1](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/8ed31e15ba14ed7356b534a90b7ea3d5a61a7f7f))
* render warnings ([#230](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/230)) ([d881fb4](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/d881fb4a5da95869fe2f9946ef596fe509921c42))
* search query sync and filter reset behavior ([#390](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/390)) ([24c9191](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/24c919153a614c299332e51e7a350135726ac7f7))
* **search:** add missing result-value CSS classes ([#442](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/442)) ([8e76e7a](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/8e76e7ab8d013e4d69a5d853b044ecae6cb64553))
* **search:** add plural sourceTable names to card link routing ([#443](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/443)) ([ae4bfec](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/ae4bfec16508fc07baab49e32f64df766eb6711d))
* **search:** correct answer filtering to use cold_id ([#429](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/429)) ([5c508a6](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/5c508a68bbd4c6beba1f4c3ded0ab901ea0ac08d))
* **search:** fix qa search card text rendering ([#431](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/431)) ([5c607a5](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/5c607a54fccff9e730589531a4db24f3646037df))
* simplify deploy workflow ([#346](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/346)) ([47746dd](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/47746dd782a6dcbfbe7ab167d2609ace2e4e5214))
* split source, oup chapter and related literature ([#335](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/335)) ([71bc27f](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/71bc27f0ca933e3e3a1d9fe401676fb9ad392cfd))
* tooltips, card header and nav on mobile ([#214](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/214)) ([f42554e](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/f42554e38914e04efcbc9df70e3f21b866e0ce0f))
* translate toggle ([#389](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/389)) ([77930eb](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/77930eb09256c730809db97db3271badc8836bd7))
* **ui:** account for sticky header in hash navigation ([#391](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/391)) ([cb496db](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/cb496db530536aecab065740ae9ece837731c3f3))
* **ui:** add error handling to components missing error states ([#379](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/379)) ([781dbb5](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/781dbb5c75a4627c9ffe8f2691b4362281c803f2))
* **ui:** improve login button contrast and remove create account button ([#394](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/394)) ([78b00e7](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/78b00e748210f311961191b713566c006b122d22))
* **ui:** smooth scroll and animations ([#453](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/453)) ([7c427a0](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/7c427a055a59e332416cfdf669eb857f2b7dd437))
* update signup link to redirect to login with screen hint ([#375](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/375)) ([a8501f7](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/a8501f746aba1e6b5794ea3bd01c616012ce57da))


### Performance Improvements

* **frontend:** cut homepage LCP and shrink render-blocking critical path ([#502](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/502)) ([802dd7b](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/802dd7bb2ca60bc3df620180a109a5f8f3e3a7bf))
* **frontend:** cut LCP, shrink render-blocking CSS, decompose styles.css into components ([#516](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/516)) ([2e634d5](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/2e634d5122ca4acd7751d638b277b1233d60f91f))
* **homepage:** paginate full_table and defer non-critical components ([#494](https://github.com/Choice-of-Law-Dataverse/cold-web-app/issues/494)) ([53b273e](https://github.com/Choice-of-Law-Dataverse/cold-web-app/commit/53b273e8042abae07595d9a2f185418be73408c4))
