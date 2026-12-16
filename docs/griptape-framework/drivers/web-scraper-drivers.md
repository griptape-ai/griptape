---
search:
  boost: 2
---

## Overview

Web Scraper Drivers can be used to scrape text from the web. They are used by [WebLoader](../../reference/griptape/loaders/web_loader.md) to provide its functionality. All Web Scraper Drivers implement the following methods:

- `scrape_url()` scrapes text from a website and returns a [TextArtifact](../../reference/griptape/artifacts/text_artifact.md). The format of the scrapped text is determined by the Driver.

## Web Scraper Drivers

### Proxy

The [ProxyWebScraperDriver](../../reference/griptape/drivers/web_scraper/proxy_web_scraper_driver.md) uses the `requests` library with a provided set of proxies to do web scraping. Paid webscraping services like [ZenRows](https://www.zenrows.com/) or [ScraperAPI](https://www.scraperapi.com/) offer a way to use their API via a set of proxies passed to `requests.get()`

Requests follows redirects client-side by default. Configure the proxy to enforce destination policy on every hop, and ensure Requests sends each hop through that proxy. Griptape's public-network policy does not apply to this driver or to custom drivers.

Example using `ProxyWebScraperDriver` directly:

```python
--8<-- "docs/griptape-framework/drivers/src/web_scraper_drivers_1.py"
```

### Markdownify

`MarkdownifyWebScraperDriver.fetch_url()` and `scrape_url()` currently raise an error before launching a browser. Before browser fetching can be restored, every navigation, redirect, and subresource request must use a transport that connects to a validated IP address. The browser must block non-HTTP(S) loads such as `file://` and have no direct network path around that transport. Release tests must show that requests from service workers and popups, as well as WebSocket connections, are either blocked or subject to the same policy.

If you already have HTML, install the `drivers-web-scraper-markdownify` [extra](../index.md#extras) and pass the HTML to `MarkdownifyWebScraperDriver().extract_page(html)`. This converts the HTML to Markdown without starting a browser.

### Trafilatura

!!! info

    This driver requires the `drivers-web-scraper-trafilatura` [extra](../index.md#extras).

The [TrafilaturaWebScraperDriver](../../reference/griptape/drivers/web_scraper/trafilatura_web_scraper_driver.md) fetches web pages directly and extracts text using [Trafilatura](https://trafilatura.readthedocs.io). This is the default driver for `WebLoader` and `WebScraperTool`.

It checks every HTTP or HTTPS destination, including redirects, before connecting to a validated IP address. A hostname is rejected if any resolved address is blocked. Private networks, loopback, link-local addresses and known cloud metadata endpoints are blocked. The downloader ignores environment proxy settings, requests uncompressed responses and rejects compressed bodies.

Example of using `TrafilaturaWebScraperDriver` directly:

```python
--8<-- "docs/griptape-framework/drivers/src/web_scraper_drivers_4.py"
```
