# Third-party notices

For Crypto Research Dashboard, reviewed December 3, 2026.

## Software

The standalone dashboard uses browser-native HTML, CSS, and JavaScript. Its published page bundles no third-party libraries, fonts, or images. If you turn on usage analytics, a separate page loads Google Tag Manager to count app opens. The catalog updater uses the Python standard library. The macOS launcher uses the system shell. Python and Zsh are runtime prerequisites and are supplied separately. [Python source and license](https://docs.python.org/3/license.html) · [Zsh source and license](https://github.com/zsh-users/zsh/blob/master/LICENCE)

The GitHub Pages workflow runs the following actions on GitHub’s runners. Their code and dependencies stay on the build runner.

| Component | Purpose | Upstream license |
| --- | --- | --- |
| [actions/checkout@v6](https://github.com/actions/checkout/tree/v6) | Check out the repository | [MIT](https://github.com/actions/checkout/blob/v6/LICENSE) |
| [actions/configure-pages@v5](https://github.com/actions/configure-pages/tree/v5) | Read Pages configuration | [MIT](https://github.com/actions/configure-pages/blob/v5/LICENSE) |
| [actions/upload-pages-artifact@v4](https://github.com/actions/upload-pages-artifact/tree/v4) | Package the website | [MIT](https://github.com/actions/upload-pages-artifact/blob/v4/LICENSE) |
| [actions/upload-artifact@v4.6.2](https://github.com/actions/upload-artifact/tree/ea165f8d65b6e75b540449e92b4886f43607fa02) | Upload the package via the Pages upload action | [MIT](https://github.com/actions/upload-artifact/blob/ea165f8d65b6e75b540449e92b4886f43607fa02/LICENSE) |
| [actions/deploy-pages@v4](https://github.com/actions/deploy-pages/tree/v4) | Deploy to GitHub Pages | [MIT](https://github.com/actions/deploy-pages/blob/v4/LICENSE) |

## Market and network data

The dashboard fetches these figures in the browser and saves selected records in the user’s browser. The GitHub Pages build does not publish a copy of either dataset.

| Provider | What the app uses | Attribution and terms |
| --- | --- | --- |
| DefiLlama | Public endpoint catalogs, USD prices, and protocol fees. The app selects a month-end price quote and sums daily fees by month. | Credit DefiLlama. Its terms restrict republication without permission and commercial exploitation without prior written consent. [Free API documentation](https://api-docs.defillama.com/llms-free.txt) · [Terms of use](https://defillama.com/terms) |
| Coin Metrics, Inc. | Community API daily transaction counts, active addresses, and current on-chain supply (`SplyCur`). The app sums transactions, averages active addresses, and uses the last day’s on-chain supply to estimate circulating supply and, with the saved price, market cap. | Credit Coin Metrics, Inc., link to the license and original source, and identify the monthly calculations when sharing under the license. [Community API terms](https://github.com/coinmetrics/docs-website/blob/master/api.md) · [Dataset license notice](https://github.com/coinmetrics/data/blob/master/LICENSE) · [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) |

## Public token sale catalog

The default shared catalog publishes structured sale facts read from MetaDAO program accounts and token metadata on Solana. Each row links to its record on the Solana Explorer. The MetaDAO and Metaplex repositories are format references for reading the blockchain. The app ships neither project’s program code. Solana’s public RPC is rate-limited. [MetaDAO programs](https://github.com/metaDAOproject/programs) · [Metaplex token metadata](https://github.com/metaplex-foundation/mpl-token-metadata) · [Solana RPC documentation](https://solana.com/docs/references/clusters)

The local catalog updater also supports these sources. The shared catalog skips them unless the repository owner configures their inclusion after confirming permission for automated collection and public redistribution.

| Source | What the app reads | Provider terms |
| --- | --- | --- |
| Fjord Foundry | Its public sitemap supplies contract links. The app reads sale facts directly from contracts through public Ethereum, Polygon, BNB Chain, Sonic, and Base RPC endpoints. | [Sitemap](https://v4.fjordfoundry.com/sitemap.xml) · [Terms of use](https://v4.fjordfoundry.com/terms-of-use/) |
| PancakeSwap CAKE.PAD | Sale terms reported through the governance forum’s CAKE.PAD RSS feed. | [RSS feed](https://forum.pancakeswap.finance/tag/cake-pad.rss) · [Forum guidelines](https://forum.pancakeswap.finance/guidelines) · [Forum terms](https://forum.pancakeswap.finance/tos) |
| CoinList | Sale terms reported through CoinList’s public blog RSS feeds. | [Announcements feed](https://blog.coinlist.co/tag/adopters/rss/) · [General blog feed](https://blog.coinlist.co/rss/) · [Terms of service](https://coinlist.co/terms) |

Fjord contract access uses [PublicNode](https://publicnode.com/), [BNB Chain](https://docs.bnbchain.org/bnb-smart-chain/developers/json_rpc/json-rpc-endpoint/), [Sonic](https://docs.soniclabs.com/sonic/rpc), and [Base](https://docs.base.org/base-chain/quickstart/connecting-to-base). Public access and attribution alone do not establish a right to redistribute data. The release workflow leaves announcement excerpts out of the shared catalog and excludes the generated local catalog.

The dashboard’s explanatory guide links to the original research references in Help. Provider names identify the origin of the data.
