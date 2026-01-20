# Configuring CSS Selectors for Strategy.com Financial Documents

## Overview

Strategy.com (formerly MicroStrategy) blocks automated HTTP requests with 403 Forbidden responses. This is common for investor relations pages that want to prevent scraping. To configure the finstat scraper, you'll need to manually inspect the page HTML and update the CSS selectors in the configuration file.

This guide walks you through:
1. Inspecting the page HTML structure
2. Identifying the correct CSS selectors
3. Updating the YAML configuration
4. Testing and validating your setup

---

## Step 1: Inspect the Page HTML

### Open Developer Tools

1. Navigate to: https://www.strategy.com/financial-documents
2. Open your browser's Developer Tools:
   - **Chrome/Edge**: Right-click → "Inspect" (or press `F12`)
   - **Firefox**: Right-click → "Inspect Element"
   - **Safari**: Enable Developer menu in Preferences → Develop → Show Web Inspector

### Locate the Document Listing

In the Elements panel, look for where SEC filings are listed. Common HTML structures include:

#### Pattern A: HTML Table
```html
<table class="sec-filings" id="documents-table">
  <thead>
    <tr>
      <th>Date</th>
      <th>Document</th>
      <th>Type</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>Jan 15, 2024</td>
      <td><a href="/docs/8k-2024-01-15.pdf">Form 8-K - Current Report</a></td>
      <td>8-K</td>
    </tr>
  </tbody>
</table>
```

#### Pattern B: Div Cards/Grid
```html
<div class="documents-grid">
  <div class="document-card">
    <span class="date">Jan 15, 2024</span>
    <a href="/docs/8k.pdf" class="doc-link">Form 8-K</a>
    <span class="doc-type">8-K</span>
  </div>
</div>
```

#### Pattern C: Unordered List
```html
<ul class="filing-list">
  <li class="filing-item">
    <time datetime="2024-01-15">Jan 15, 2024</time>
    <a href="/docs/8k.pdf">Form 8-K - Current Report</a>
  </li>
</ul>
```

### Extract a Sample HTML Snippet

1. In the Elements panel, find one document row/card
2. Right-click on it → "Copy" → "Copy element"
3. Paste it somewhere to analyze

---

## Step 2: Map HTML Elements to Selectors

### Information to Identify

For each document entry, identify these elements:

| Field | What to Find | Example Selector |
|-------|--------------|------------------|
| **Container** | The table/list holding all documents | `table.sec-filings`, `div.documents-grid` |
| **Row/Item** | Each individual document entry | `tbody tr`, `div.document-card`, `li.filing-item` |
| **Date** | Element containing the filing date | `td:nth-child(1)`, `.date`, `time` |
| **Title/Link** | Element with document name AND href | `td a`, `a.doc-link`, `.filing-item a` |
| **Type** | Element showing "8-K", "10-K", etc. | `td:nth-child(3)`, `.doc-type` |

### CSS Selector Syntax Quick Reference

| Selector | Meaning |
|----------|---------|
| `table` | Any `<table>` element |
| `table.classname` | Table with class "classname" |
| `table#idname` | Table with id "idname" |
| `tbody tr` | All `<tr>` inside `<tbody>` |
| `td:nth-child(1)` | First `<td>` in a row |
| `td:nth-child(2) a` | Link inside second `<td>` |
| `div.card a.title` | Link with class "title" inside div with class "card" |
| `[data-type="8k"]` | Element with data attribute |

### Tips for Finding the Right Selectors

1. **Use unique classes/IDs when available** - More reliable than position-based selectors
2. **Test in Console** - Run `document.querySelectorAll('your-selector')` in the browser console
3. **Avoid fragile selectors** - `div > div > div > span` breaks easily if HTML changes
4. **Prefer semantic elements** - `table`, `time`, `a` are more stable than generic `div`/`span`

---

## Step 3: Update the YAML Configuration

Edit the file: `config/sources/strategy_financial.yaml`

### Before (placeholder selectors):
```yaml
discovery:
  selectors:
    table: "table.financial-documents"
    rows: "tbody tr"
    date: "td:nth-child(1)"
    title: "td:nth-child(2) a"
    link: "td:nth-child(2) a"
    type: "td:nth-child(3)"
```

### Example: Table-Based Layout
If the page uses a table like:
```html
<table id="sec-filings-table" class="data-table">
  <tbody>
    <tr>
      <td class="filing-date">01/15/2024</td>
      <td class="filing-name"><a href="...">8-K Current Report</a></td>
      <td class="filing-type">8-K</td>
    </tr>
  </tbody>
</table>
```

Update to:
```yaml
discovery:
  selectors:
    table: "table#sec-filings-table"
    rows: "tbody tr"
    date: "td.filing-date"
    title: "td.filing-name a"
    link: "td.filing-name a"
    type: "td.filing-type"

  date_format: "%m/%d/%Y"
```

### Example: Card/Grid Layout
If the page uses a card-based layout:
```html
<div class="filings-container">
  <div class="filing-card" data-doc-type="8-K">
    <span class="card-date">January 15, 2024</span>
    <a class="card-title" href="/investor/sec/8k-01152024.pdf">
      Current Report (8-K)
    </a>
  </div>
</div>
```

Update to:
```yaml
discovery:
  selectors:
    table: "div.filings-container"    # Container (not actually a table)
    rows: "div.filing-card"           # Each card is a "row"
    date: "span.card-date"
    title: "a.card-title"
    link: "a.card-title"
    type: "[data-doc-type]"           # Use data attribute

  date_format: "%B %d, %Y"            # "January 15, 2024"
```

### Date Format Reference

| Format Code | Meaning | Example |
|-------------|---------|---------|
| `%Y-%m-%d` | ISO date | 2024-01-15 |
| `%m/%d/%Y` | US format | 01/15/2024 |
| `%d/%m/%Y` | EU format | 15/01/2024 |
| `%b %d, %Y` | Abbrev month | Jan 15, 2024 |
| `%B %d, %Y` | Full month | January 15, 2024 |
| `%Y%m%d` | Compact | 20240115 |

---

## Step 4: Validate the Configuration

### Check YAML Syntax
```bash
finstat validate --sources
```

### Test Discovery (Dry Run)
```bash
# This will fail with 403, but tests config loading
finstat run strategy_financial --dry-run
```

### Manual HTML Test

Save the page HTML locally, then test parsing:

1. In browser, view page source (Ctrl+U / Cmd+U)
2. Save as `test_page.html`
3. Test selectors with Python:

```python
from bs4 import BeautifulSoup

with open('test_page.html', 'r') as f:
    soup = BeautifulSoup(f.read(), 'lxml')

# Test your selectors
table = soup.select_one('YOUR_TABLE_SELECTOR')
print(f"Found table: {table is not None}")

rows = soup.select('YOUR_ROW_SELECTOR')
print(f"Found {len(rows)} rows")

for row in rows[:3]:  # First 3 rows
    date = row.select_one('YOUR_DATE_SELECTOR')
    link = row.select_one('YOUR_LINK_SELECTOR')
    doc_type = row.select_one('YOUR_TYPE_SELECTOR')

    print(f"Date: {date.get_text(strip=True) if date else 'N/A'}")
    print(f"Link: {link.get('href') if link else 'N/A'}")
    print(f"Type: {doc_type.get_text(strip=True) if doc_type else 'N/A'}")
    print("---")
```

---

## Step 5: Handle 403 Blocking

Since Strategy.com blocks automated requests, you have several options:

### Option A: Use Browser Automation (Recommended)

Create a custom connector using Playwright or Selenium:

```python
# Future enhancement: src/finstat/connectors/browser.py
from playwright.sync_api import sync_playwright

def fetch_with_browser(url: str) -> str:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(url)
        page.wait_for_selector('table')  # Wait for content
        html = page.content()
        browser.close()
        return html
```

### Option B: Manual Download Workflow

1. Manually download PDFs from the website
2. Place them in `data/sources/strategy_financial/`
3. Run extraction on local files:

```bash
# Future CLI command
finstat extract-local data/sources/strategy_financial/*.pdf --schema sec_8k
```

### Option C: Use SEC EDGAR Directly

Strategy.com's SEC filings are also available on EDGAR:

```yaml
# config/sources/strategy_sec_edgar.yaml
source:
  name: strategy_sec_edgar
  connector: sec_edgar
  base_url: https://www.sec.gov/cgi-bin/browse-edgar

  discovery:
    company_cik: "0001050446"  # MicroStrategy/Strategy Inc CIK
    filing_types:
      - 8-K
      - 10-K
      - 10-Q
```

### Option D: RSS Feed

Many IR sites offer RSS feeds that are less restricted:
- Check for: `https://www.strategy.com/investor-relations/rss`
- Or look for a "Subscribe" or "RSS" link on the page

---

## Troubleshooting

### "Table not found with selector"
- Verify the selector in browser console: `document.querySelector('your-selector')`
- The page may load content dynamically via JavaScript
- Try waiting for the element or use browser automation

### "Could not parse date"
- Check the `date_format` matches the actual format on the page
- Log the raw date text to see what's being extracted
- Try multiple format patterns

### "No link found in row"
- The link might be in a different column or nested element
- Check if the link is actually a `<button>` with JavaScript click handler
- Inspect the `href` attribute - it might be `javascript:void(0)`

### Documents Not Being Discovered
- Verify `type_patterns` match the text on the page
- Check `include_doc_types` filter isn't excluding everything
- Ensure `lookback_days` is large enough

### Rate Limiting / Blocking
- Increase `delay_between_documents`
- Add more realistic headers in the connector
- Consider using proxies or browser automation

---

## Complete Configuration Example

Here's a fully configured source file:

```yaml
# config/sources/strategy_financial.yaml

source:
  name: strategy_financial
  connector: html_table
  base_url: https://www.strategy.com/financial-documents
  is_active: true

  discovery:
    # CSS selectors - configured for Strategy.com structure
    selectors:
      table: "div.sec-filings-container"
      rows: "div.filing-row"
      date: "span.filing-date"
      title: "a.filing-link"
      link: "a.filing-link"
      type: "span.filing-type"

    # Date format: "January 15, 2024"
    date_format: "%B %d, %Y"

    # Document type patterns
    type_patterns:
      - pattern: "8-K"
        doc_type: SEC_8K
      - pattern: "10-K"
        doc_type: SEC_10K
      - pattern: "10-Q"
        doc_type: SEC_10Q
      - pattern: "Annual Report"
        doc_type: SEC_10K
      - pattern: "Quarterly Report"
        doc_type: SEC_10Q

    pagination:
      type: none

  rate_limit:
    requests_per_second: 0.5  # Be gentle
    delay_between_documents: 2.0
    max_retries: 3
    retry_delay_seconds: 5.0

  filters:
    include_doc_types:
      - SEC_8K
    exclude_doc_types: []
    lookback_days: 90

  extraction:
    - schema: sec_8k
      enabled: true
```

---

## Next Steps After Configuration

1. **Test the selectors** using the Python script above
2. **Run a dry-run** to verify discovery works
3. **Start with a small lookback** (e.g., 7 days) for initial testing
4. **Monitor the logs** for parsing errors
5. **Validate extracted data** in the database

```bash
# Full workflow
finstat validate --all
finstat run strategy_financial --dry-run
finstat run strategy_financial --lookback-days 7
finstat status
finstat export strategy_financial --format json --output ./exports/
```

---

## Additional Resources

- [CSS Selectors Reference (MDN)](https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_Selectors)
- [BeautifulSoup Documentation](https://www.crummy.com/software/BeautifulSoup/bs4/doc/)
- [SEC EDGAR Company Search](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&company=strategy&type=8-K)
- [Strategy Inc Investor Relations](https://www.strategy.com/investor-relations)
