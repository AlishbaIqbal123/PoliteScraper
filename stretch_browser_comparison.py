"""
Stretch goal: Browser cost comparison.
Fetches quotes.toscrape.com/js using plain requests and Playwright.
Measures time and memory overhead of both.
"""

import time
import os
import psutil
import requests
from playwright.sync_api import sync_playwright

URL = "http://quotes.toscrape.com/js"

def get_memory_usage() -> float:
    # Returns the RSS memory of the current process in MiB
    process = psutil.Process(os.getpid())
    return process.memory_info().rss / (1024 * 1024)

def measure_requests():
    print("--- Measuring Requests ---")
    mem_before = get_memory_usage()
    start_time = time.perf_counter()
    
    resp = requests.get(URL)
    
    end_time = time.perf_counter()
    mem_after = get_memory_usage()
    
    duration = end_time - start_time
    mem_diff = mem_after - mem_before
    
    # Check if quotes are in response
    has_quotes = "The world as we have created it" in resp.text
    
    print(f"Time taken: {duration:.4f} seconds")
    print(f"Memory before: {mem_before:.2f} MiB")
    print(f"Memory after: {mem_after:.2f} MiB")
    print(f"Memory difference: {mem_diff:.2f} MiB")
    print(f"Quotes found in HTML: {has_quotes}")
    return duration, mem_diff, has_quotes

def measure_playwright():
    print("\n--- Measuring Playwright ---")
    mem_before = get_memory_usage()
    start_time = time.perf_counter()
    
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(URL)
        # Wait for quotes to render
        page.wait_for_selector(".quote")
        content = page.content()
        browser.close()
        
    end_time = time.perf_counter()
    mem_after = get_memory_usage()
    
    duration = end_time - start_time
    mem_diff = mem_after - mem_before
    
    # Check if quotes are in response
    has_quotes = "The world as we have created it" in content
    
    print(f"Time taken: {duration:.4f} seconds")
    print(f"Memory before: {mem_before:.2f} MiB")
    print(f"Memory after: {mem_after:.2f} MiB")
    print(f"Memory difference: {mem_diff:.2f} MiB")
    print(f"Quotes found in HTML: {has_quotes}")
    return duration, mem_diff, has_quotes

if __name__ == "__main__":
    req_time, req_mem, req_quotes = measure_requests()
    pw_time, pw_mem, pw_quotes = measure_playwright()
    
    print("\n=== SUMMARY ===")
    print(f"Requests: Time = {req_time:.4f}s, Mem Diff = {req_mem:.2f} MiB, Found Quotes = {req_quotes}")
    print(f"Playwright: Time = {pw_time:.4f}s, Mem Diff = {pw_mem:.2f} MiB, Found Quotes = {pw_quotes}")
    print(f"Slowdown factor: {pw_time / max(req_time, 0.001):.1f}x")
    print(f"Memory overhead multiplier: {pw_mem / max(req_mem, 0.001):.1f}x (based on process state diff)")
