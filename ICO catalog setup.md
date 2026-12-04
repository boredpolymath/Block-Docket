# Automatic token sale suggestions

Browse **Public sales** on the Watchlist. Use **Track sale** to open a prefilled listing, or choose **Find or add a sale** and type a project name or ticker. Enable **Search all sales** to include past sales and listings with unconfirmed dates. A result shows the launchpad and, where available, the network and sale status. Selecting a result adds the reported dates, any available offer price and hard cap, and a source reference. Select the tracked asset in the Watchlist to see its offering snapshot. Use **Sale details → Edit sale terms** for any details you already know. Closing the dialog returns you to the same place. A minimum raise or raise target appears under its own label. Later changes to sale dates or terms appear under **Review sale changes**. The last successful catalog remains usable offline.

Open **Research** from the main navigation and select the token. The app can fill in the **Token unlock schedule** under **Token design and supply** when a supported announcement lists exact dates and token amounts. It keeps the announcement link with the imported entries. Percentages and schedules tied to an unknown launch date need more information before they can be added as dated entries. The app preserves existing edits and removals during catalog refreshes. When you’ve verified that a token trades publicly, use **Confirm public trading** from **ICO details** to enable Metrics.

| Source | Coverage |
| --- | --- |
| [MetaDAO](https://github.com/metaDAOproject/programs) | Public sale accounts from the v0.6, v0.7, and v0.8 Solana launch programs. Names and tickers come from on-chain token metadata. |
| [Fjord Foundry](https://v4.fjordfoundry.com/sitemap.xml) | Recent Ethereum, Base, BNB Chain, Polygon, and Sonic sale contracts in Fjord’s public sitemap. Names, tickers, and dates come from the contracts. |
| [PancakeSwap CAKE.PAD](https://forum.pancakeswap.finance/tag/cake-pad.rss) | CAKE.PAD sale announcements from PancakeSwap’s governance forum. |
| [CoinList](https://blog.coinlist.co/tag/adopters/rss/) | Token sale announcements from CoinList’s public blog feeds. |

These sources need no API credentials. Coverage depends on their public records. The app leaves unreported details blank, so users can check the source before using them in their research.

## Local dashboard on macOS

Open **Open Crypto Research.command**. It opens the dashboard from disk and refreshes the catalog if it is missing or over six hours old. Python 3.9 or later runs the updater. Once the first refresh completes, reopen **Find or add a sale** to see the suggestions. The HTML also opens directly and can read an existing local catalog.

To refresh from a terminal, run:

```sh
python3 scripts/refresh-ico-catalog.py --local outputs/ico-catalog.local.js
```

An unavailable source keeps its prior listings and check dates. If all sources fail, the updater leaves the last snapshot intact.

## GitHub Pages release

Pull requests and pushes to `main` validate the public package without deploying. To run the same checks locally, use a fresh output path and run:

```sh
bash scripts/stage-pages.sh work/pages-preview
python3 scripts/check-pages.py work/pages-preview
```

Open `work/pages-preview/index.html` directly to inspect the staged dashboard. For release approval, review the data sources, confirm the latest validation passed, and keep `CRYPTO_RESEARCH_PAGES` unset until you intend to publish.

In the repository settings, choose **GitHub Actions** as the Pages source. When ready to publish, set the Actions variable `CRYPTO_RESEARCH_PAGES` to `enabled` and run **Block Docket Pages** from the default branch. The workflow refreshes the shared catalog every six hours and deploys the standalone dashboard, public catalog, app icons, and license notices. No repository secrets or user credentials are needed.

The shared catalog starts with MetaDAO’s on-chain records. After obtaining permission to use and republish another provider’s listings, add its identifier to the space-separated Actions variable `ICO_PUBLIC_SOURCES`. Available identifiers are `fjord`, `cakepad`, and `coinlist`. The next deployment applies the setting to fresh listings and earlier cached listings. See [Third-party notices](THIRD_PARTY_NOTICES.md) for the official terms.

To move saved research to the hosted version, use **Settings & data → Export JSON** in the disk copy and **Restore JSON** in the hosted copy.

## Trading history

**Add & fetch** imports up to six completed months for a matched trading asset. The dashboard checks for new months while open online and fills missing figures. To change the setting for an asset, open **Asset settings → Edit asset → Keep monthly trading metrics up to date**.
