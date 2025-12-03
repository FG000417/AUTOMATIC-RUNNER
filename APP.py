from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
import pandas as pd
import time
import os
import traceback
import getpass   # 用來隱藏密碼輸入

# ====== 初始化設定 ======
CHROMEDRIVER_PATH = r"C:\Users\FG000417\Downloads\chromedriver-win64\chromedriver-win64\chromedriver.exe"
DOWNLOAD_DIR = r"C:\Users\FG000417\Attatchments"

service = Service(CHROMEDRIVER_PATH)
options = Options()
prefs = {
    "download.prompt_for_download": False,
    "download.directory_upgrade": True,
    "safebrowsing.enabled": True,
    "download.default_directory": DOWNLOAD_DIR
}
options.add_experimental_option("prefs", prefs)
options.add_argument("--start-maximized")
options.add_argument("--disable-popup-blocking")
options.add_argument("--disable-features=InsecureDownloadWarnings")

driver = webdriver.Chrome(service=service, options=options)

# ====== 公司代號對照表（value → 中文名稱）======
company_mapping = {
    '54311109': '一擊',
    '76737846': '芬格職福會',
    '90075430': '博格',
    '90360315': '悅格',
    '93159996': '菁英協會',
    '95430206': 'YunYi',
    'BGHG': '香港博格',
    'F4A': '芬格',
    'FGHG': 'FINGERHG'
}
erp_mapping_by_companyid = {
    "F4A": {
        "AP01": "豪神運營",
        "AP02": "豪神周邊商",
        "AP03": "原創包裝物",
        "AP04": "原創商品",
        "AP05": "其他",
        "AP06": "一般付款單",
        "AP07": "研七商品",
        "AP08": "DC運營"
    },
    # 其他公司代號（非芬格）使用這組
    "DEFAULT": {
        "AP01": "麻將運營",
        "AP06": "一般付款單"
    }
}

# ====== 欄位定義 ======
target_ids = {
    "公司代號": "MasterPage_MasterPageContent_companyid_ddl",
    "填表人": "MasterPage_MasterPageContent_creatorcode_txt",
    "申請人": "MasterPage_MasterPageContent_applicant_txt",
    "申請人部門": "MasterPage_MasterPageContent_applicantdeptid_txt",
    "申請日期": "MasterPage_MasterPageContent_applicationdate_txt",
    "ERP單別": "MasterPage_MasterPageContent_erpformid_txt",
    "帳款日期": "MasterPage_MasterPageContent_accountdate_txt",
    "廠商代號": "MasterPage_MasterPageContent_payto_txt",
    "幣別": "MasterPage_MasterPageContent_currencycode_txt",
    "付款條件": "MasterPage_MasterPageContent_paymentcondition_txt",
    "憑證費用": "MasterPage_MasterPageContent_invoicedate_txt",
    "賣方統編": "MasterPage_MasterPageContent_sellerstaxidnumber_txt"
}
rows = []
errors = []

# ====== 登入流程 ======
def login():
    # 使用者輸入帳號密碼
    username = input("請輸入帳號: ")
    password = getpass.getpass("請輸入密碼: ")

    driver.get("http://192.168.128.217/efnet/src/_Common/AppUtil/FrameSet/CollectData.aspx")
    WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.ID, "txtName"))).send_keys(username)
    driver.find_element(By.ID, "txtPassword").send_keys(password)
    driver.find_element(By.ID, "imgBtnLogin").click()

# ====== 點擊指定文字 ======
def click_by_text(text):
    driver.switch_to.default_content()
    frames = driver.find_elements(By.TAG_NAME, "frame")
    for i, frame in enumerate(frames):
        driver.switch_to.default_content()
        driver.switch_to.frame(frame)
        try:
            el = driver.find_element(By.XPATH, f"//*[contains(text(), '{text}')]")
            el.click()
            print(f"✅ 點擊『{text}』在第 {i} 個 frame")
            return True
        except:
            continue
    return False

# ====== 進入表單列表頁面 ======
def enter_form_list():
    click_by_text("表單追蹤處理")
    click_by_text("收件資料匣")
    driver.switch_to.default_content()
    driver.switch_to.frame("main")
    sub_frames = driver.find_elements(By.TAG_NAME, "frame") + driver.find_elements(By.TAG_NAME, "iframe")
    for sub in sub_frames:
        try:
            driver.switch_to.default_content()
            driver.switch_to.frame("main")
            driver.switch_to.frame(sub)
            Select(driver.find_element(By.ID, "ddlFilterFormCombo")).select_by_visible_text("廠商應付申請單(EPMF22)")
            Select(driver.find_element(By.ID, "ddlFilterFormCombo2")).select_by_visible_text("所有簽核表單")
            Select(driver.find_element(By.ID, "DscDropDownList1_ddl")).select_by_visible_text("30")
            
            break
        except:
            continue

# ====== 擷取費用明細（多筆） ======
def extract_fee_details():
    fee_fields = {
        "項目": 0,
        "來源": 1,
        "會計科目": 8,
        "專案代號": 6,
        "原幣未稅金額": 10,
        "原幣稅額": 11,
        "原幣含稅金額": 12,
        "摘要": 16
    }
    fee_rows = []
    for i in range(30):
        row = {}
        empty = True
        for label, col_index in fee_fields.items():
            cell_id = f"GridUserControl1-cell-{col_index}-{i}"
            try:
                cell = driver.find_element(By.ID, cell_id)
                driver.execute_script("arguments[0].scrollIntoView(true);", cell)
                time.sleep(0.1)  # 等待 render
                text = cell.text.strip()
                row[label] = text
                if text:
                    empty = False
            except:
                row[label] = ""
        if not empty:
            print(f"✅ 擷取第 {i+1} 筆費用明細：{row}")
            fee_rows.append(row)
        else:
            print(f"⛔ 第 {i+1} 筆為空，停止擷取")
            break
    return fee_rows

# ====== 主流程 ======
login()
enter_form_list()

# ====== 主流程：逐筆點擊表單並擷取資料 ======
form_index = 0
while True:
    try:
        driver.switch_to.default_content()
        WebDriverWait(driver, 10).until(EC.frame_to_be_available_and_switch_to_it((By.NAME, "main")))
        sub_frames = driver.find_elements(By.TAG_NAME, "frame") + driver.find_elements(By.TAG_NAME, "iframe")
        target_frame = None
        for sub in sub_frames:
            try:
                driver.switch_to.default_content()
                driver.switch_to.frame("main")
                driver.switch_to.frame(sub)
                tds = driver.find_elements(By.XPATH, "//td[@title='廠商應付申請單']")
                if tds:
                    target_frame = sub
                    break
            except:
                continue

        if not target_frame or form_index >= len(tds):
            print("✅ 所有表單已處理完畢")
            break

        td = tds[form_index]
        form_index += 1
        driver.execute_script("arguments[0].scrollIntoView(true);", td)
        td.click()
        WebDriverWait(driver, 10).until(lambda d: d.execute_script("return document.readyState") == "complete")

        # 切入表單頁面 frame
        found = False
        driver.switch_to.default_content()
        main_frames = driver.find_elements(By.TAG_NAME, "frame")
        for main in main_frames:
            try:
                driver.switch_to.default_content()
                driver.switch_to.frame(main)
                sub_frames = driver.find_elements(By.TAG_NAME, "frame") + driver.find_elements(By.TAG_NAME, "iframe")
                for sub in sub_frames:
                    try:
                        driver.switch_to.default_content()
                        driver.switch_to.frame(main)
                        driver.switch_to.frame(sub)
                        if WebDriverWait(driver, 5).until(EC.presence_of_element_located((By.ID, target_ids["公司代號"]))):
                            print("✅ 成功切入表單頁面")
                            found = True
                            break
                    except:
                        continue
                if found:
                    break
            except:
                continue

        if found:
            try:
                row = {}

                # 擷取表單單號
                try:
                    form_no_el = driver.find_element(By.ID, "MasterPage_txtFlowMessage")
                    form_no = form_no_el.text.strip()
                except:
                    form_no = ""

                # 擷取欄位資料
                for label, element_id in target_ids.items():
                    try:
                        el = driver.find_element(By.ID, element_id)
                        row[label] = el.get_attribute("value").strip()
                    except:
                        row[label] = ""

                # 替代代號欄位為中文名稱（若有對應的 txt2 元素）
                replace_fields = {
                    "填表人": "MasterPage_MasterPageContent_creatorcode_txt2",
                    "申請人": "MasterPage_MasterPageContent_applicant_txt2",
                    "申請人部門": "MasterPage_MasterPageContent_applicantdeptid_txt2",
                    "廠商代號": "MasterPage_MasterPageContent_payto_txt2"
                }

                for label, span_id in replace_fields.items():
                    try:
                        span_el = driver.find_element(By.ID, span_id)
                        row[label] = span_el.text.strip()
                    except:
                        pass  # 如果找不到就保留原本的代號

                # 取得公司代號並轉換為中文名稱

                company_id = row.get("公司代號", "")
                company_name = company_mapping.get(company_id, f"未知代號({company_id})")

                # 解析表單單號（取第一個 "-" 前的部分）

                form_no_short = form_no.split("-")[0] if "-" in form_no else form_no

                # 重建 row，直接用公司名稱取代公司代號，並插入表單單號

                row = {
                    "公司名稱": company_name,
                    "表單單號": form_no_short,
                    **{k: v for k, v in row.items() if k != "公司代號"}
                }
                # 替代 ERP 單別為對應名稱
                erp_code = row.get("ERP單別", "")
                erp_dict = erp_mapping_by_companyid.get(company_id, erp_mapping_by_companyid["DEFAULT"])
                row["ERP單別"] = erp_dict.get(erp_code, f"未知單別({erp_code})")

                # 擷取費用明細
                fee_details = extract_fee_details()
                if fee_details:
                    for fee in fee_details:
                        row_copy = row.copy()
                        for label in [
                            "項目", "來源", "會計科目", "專案代號",
                            "原幣未稅金額", "原幣稅額", "原幣含稅金額", "摘要"
                        ]:
                            row_copy[label] = fee.get(label, "")
                        rows.append(row_copy)
                else:
                    print("⚠️ 無費用明細資料")
                    row_copy = row.copy()
                    for label in [
                        "項目", "來源", "會計科目", "專案代號",
                        "原幣未稅金額", "原幣稅額", "原幣含稅金額", "摘要"
                    ]:
                        row_copy[label] = ""
                    rows.append(row_copy)

            except Exception as e:
                print(f"❌ 表單資料擷取失敗：{e}")
                errors.append(f"第 {form_index} 筆擷取失敗：{e}")
        else:
            print("❌ 無法切入表單 frame")
            errors.append(f"第 {form_index} 筆無法切入 frame")

    except Exception as e:
        print(f"❌ 點擊第 {form_index} 筆表單失敗：{e}")
        errors.append(f"第 {form_index} 筆點擊失敗：{e}")

    # 回上一頁
    try:
        driver.switch_to.default_content()
        driver.back()
        WebDriverWait(driver, 10).until(lambda d: d.execute_script("return document.readyState") == "complete")
        print("🔙 回到表單列表頁")
    except Exception as e:
        print(f"⚠️ 回上一頁失敗：{e}")
        errors.append(f"第 {form_index} 筆回上一頁失敗：{e}")

# 回上一頁並驗證是否成功
try:
    driver.switch_to.default_content()
    driver.back()
    WebDriverWait(driver, 10).until(lambda d: d.execute_script("return document.readyState") == "complete")
    print("🔙 成功回到表單列表頁")

    # 嘗試切入 main frame
    try:
        WebDriverWait(driver, 5).until(EC.frame_to_be_available_and_switch_to_it((By.NAME, "main")))
        sub_frames = driver.find_elements(By.TAG_NAME, "frame") + driver.find_elements(By.TAG_NAME, "iframe")
        found = False
        for sub in sub_frames:
            try:
                driver.switch_to.default_content()
                WebDriverWait(driver, 5).until(EC.frame_to_be_available_and_switch_to_it((By.NAME, "main")))
                driver.switch_to.frame(sub)
                if driver.find_elements(By.ID, "ddlFilterFormCombo2"):
                    print("✅ 確認已回到表單列表頁")
                    found = True
                    break
            except:
                continue
        if not found:
            print("⚠️ 無法確認是否回到表單列表頁，但流程繼續")
    except Exception as e:
        print(f"⚠️ 無法切入 main frame：{e}，流程繼續")

except Exception as e:
    print(f"❌ 回上一頁失敗：{e}，流程繼續")
    
# 匯出 Excel
import streamlit as st
import pandas as pd
from datetime import datetime

try:
    # 建立 DataFrame
    df = pd.DataFrame(rows)

    # 👉 排序欄位順序（只保留存在的欄位）
    ordered_columns = [
        col for col in list(target_ids.keys()) + [
            "項目", "來源", "會計科目", "專案代號",
            "原幣未稅金額", "原幣稅額", "原幣含稅金額", "摘要"
        ]
        if col in df.columns
    ]

    # 如果有指定欄位順序，就重新排序
    if ordered_columns:
        df = df[ordered_columns]

    # 匯出檔案（加上時間戳記避免覆蓋）
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"廠商應付申請單_完整擷取_{timestamp}.xlsx"

    # Streamlit 下載按鈕
    st.title("📊 廠商應付申請單匯出")
    st.write("按下按鈕即可下載 Excel 檔案")

    st.download_button(
        label="⬇️ 下載 Excel",
        data=df.to_excel(index=False, engine="openpyxl"),
        file_name=filename,
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

except Exception as e:
    st.error(f"⚠️ 匯出過程發生錯誤：{e}")

# 匯出錯誤紀錄
if errors:
    try:
        with open("擷取錯誤紀錄.txt", "w", encoding="utf-8") as f:
            f.write("\n".join(errors))
        st.success("📝 已匯出錯誤紀錄：擷取錯誤紀錄.txt")
    except Exception as e:
        st.error(f"⚠️ 錯誤紀錄匯出失敗：{e}")
# 關閉瀏覽器
try:
    driver.quit()
    print("🛑 已關閉瀏覽器")
except Exception as e:
    print(f"⚠️ 關閉瀏覽器時發生錯誤：{e}")

