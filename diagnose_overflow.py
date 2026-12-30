import asyncio
from playwright.async_api import async_playwright

async def diagnose_overflow(page, viewport_width, viewport_height, label):
    doc_scroll_width = await page.evaluate("document.documentElement.scrollWidth")
    viewport_w = await page.evaluate("window.innerWidth")
    
    print(f"\n=== {label} ({viewport_width}x{viewport_height}) ===")
    print(f"document.scrollWidth: {doc_scroll_width}")
    print(f"window.innerWidth: {viewport_w}")
    print(f"Horizontal overflow: {doc_scroll_width - viewport_w}px")
    
    # Get body classes
    body_classes = await page.evaluate("document.body.className")
    print(f"Body classes: {body_classes}")
    
    # Check sidebar state
    sidebar = await page.query_selector('.sidebar, aside.sidebar, #sidebar')
    if sidebar:
        sidebar_width = await sidebar.evaluate("el => el.offsetWidth")
        sidebar_style = await sidebar.evaluate("el => window.getComputedStyle(el).width")
        print(f"Sidebar width: {sidebar_width}px, computed: {sidebar_style}")
    
    # Check main-content
    main_content = await page.query_selector('.main-content, main.main-content, #main-content')
    if main_content:
        mc = await main_content.evaluate("""el => {
            const style = window.getComputedStyle(el);
            const rect = el.getBoundingClientRect();
            return {
                width: style.width,
                marginLeft: style.marginLeft,
                marginRight: style.marginRight,
                paddingLeft: style.paddingLeft,
                paddingRight: style.paddingRight,
                boxSizing: style.boxSizing,
                offsetWidth: el.offsetWidth,
                clientWidth: el.clientWidth,
                scrollWidth: el.scrollWidth,
                rectLeft: rect.left,
                rectRight: rect.right,
                rectWidth: rect.width
            }
        }""")
        print(f"Main content: {mc}")
    
    # Check topbar
    topbar = await page.query_selector('.topbar, nav.topbar, header.topbar')
    if topbar:
        tb = await topbar.evaluate("""el => {
            const style = window.getComputedStyle(el);
            const rect = el.getBoundingClientRect();
            return {
                width: style.width,
                marginLeft: style.marginLeft,
                marginRight: style.marginRight,
                paddingLeft: style.paddingLeft,
                paddingRight: style.paddingRight,
                boxSizing: style.boxSizing,
                offsetWidth: el.offsetWidth,
                clientWidth: el.clientWidth,
                scrollWidth: el.scrollWidth,
                rectLeft: rect.left,
                rectRight: rect.right,
                rectWidth: rect.width
            }
        }""")
        print(f"Topbar: {tb}")
    
    # Find all elements that overflow viewport
    overflowing = await page.evaluate("""(viewportWidth) => {
        const results = [];
        const allElements = document.querySelectorAll('*');
        
        allElements.forEach(el => {
            const rect = el.getBoundingClientRect();
            const style = window.getComputedStyle(el);
            const scrollWidth = el.scrollWidth;
            
            if (scrollWidth > viewportWidth + 1) {
                results.push({
                    tagName: el.tagName.toLowerCase(),
                    id: el.id,
                    className: el.className,
                    selector: el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (el.className ? '.' + el.className.split(' ').join('.') : ''),
                    scrollWidth: scrollWidth,
                    clientWidth: el.clientWidth,
                    offsetWidth: el.offsetWidth,
                    boundingRect: {
                        left: rect.left,
                        top: rect.top,
                        width: rect.width,
                        height: rect.height,
                        right: rect.right
                    },
                    computedWidth: style.width,
                    computedMarginLeft: style.marginLeft,
                    computedMarginRight: style.marginRight,
                    computedPaddingLeft: style.paddingLeft,
                    computedPaddingRight: style.paddingRight,
                    computedBoxSizing: style.boxSizing,
                    overflowX: style.overflowX,
                    overflowY: style.overflowY,
                    position: style.position,
                    left: style.left,
                    right: style.right
                });
            }
        });
        
        results.sort((a, b) => b.scrollWidth - a.scrollWidth);
        return results;
    }""", viewport_w)
    
    print(f"\nOverflowing elements ({len(overflowing)} found):")
    for i, el in enumerate(overflowing[:20]):
        print(f"\n  {i+1}. {el['selector']}")
        print(f"     scrollWidth: {el['scrollWidth']}, clientWidth: {el['clientWidth']}, offsetWidth: {el['offsetWidth']}")
        print(f"     boundingRect: left={el['boundingRect']['left']:.1f}, right={el['boundingRect']['right']:.1f}, width={el['boundingRect']['width']:.1f}")
        print(f"     computed: width={el['computedWidth']}, marginL={el['computedMarginLeft']}, marginR={el['computedMarginRight']}, paddingL={el['computedPaddingLeft']}, paddingR={el['computedPaddingRight']}")
        print(f"     boxSizing={el['computedBoxSizing']}, overflowX={el['overflowX']}, position={el['position']}, left={el['left']}, right={el['right']}")
    
    return overflowing

async def main():
    base_url = "http://127.0.0.1:8080"
    login_url = f"{base_url}/accounts/login/"
    dashboard_url = f"{base_url}/enterprise/enterprise-dashboard-hub"
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        
        # First login at desktop viewport
        context = await browser.new_context(viewport={"width": 1440, "height": 900})
        page = await context.new_page()
        await page.goto(login_url, wait_until="networkidle")
        
        # Login
        await page.wait_for_selector('input[type="text"], input[name="username"]', timeout=10000)
        await page.fill('input[type="text"]', 'admin')
        await page.fill('input[name="password"]', 'admin')
        await page.click('button[type="submit"]')
        await page.wait_for_load_state("networkidle", timeout=15000)
        
        # Navigate to dashboard
        await page.goto(dashboard_url, wait_until="networkidle")
        await page.wait_for_load_state("domcontentloaded")
        
        # Get cookies
        cookies = await context.cookies()
        await browser.close()
    
    # Test multiple viewports with sidebar expanded and collapsed
    viewports = [
        (1440, 900, "Desktop"),
        (1280, 800, "Laptop"),
        (1024, 768, "Tablet Landscape"),
        (820, 1180, "Tablet Portrait"),
        (390, 844, "Mobile 390"),
        (320, 700, "Mobile 320"),
    ]
    
    for viewport in viewports:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(viewport={"width": viewport[0], "height": viewport[1]})
            await context.add_cookies(cookies)
            page = await context.new_page()
            await page.goto(dashboard_url, wait_until="networkidle")
            await page.wait_for_load_state("domcontentloaded")
            
            # First test with sidebar collapsed (default based on body class)
            await diagnose_overflow(page, viewport[0], viewport[1], f"{viewport[2]} - Collapsed")
            
            # Try to expand sidebar if there's a toggle
            try:
                toggle = await page.query_selector('.sidebar-toggle, .sidebar-toggler, button[aria-label*="sidebar"], button[aria-label*="menu"], .hamburger, .menu-toggle')
                if toggle:
                    await toggle.click()
                    await page.wait_for_timeout(500)
                    await diagnose_overflow(page, viewport[0], viewport[1], f"{viewport[2]} - Expanded")
            except:
                pass
            
            await browser.close()

if __name__ == "__main__":
    asyncio.run(main())