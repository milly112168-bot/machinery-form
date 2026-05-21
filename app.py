from flask import Flask, request, send_file, jsonify
from flask_cors import CORS
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import io, base64, os, urllib.request, zipfile, tempfile

app = Flask(__name__)
CORS(app)

FONT_DIR = '/tmp/fonts'
FONT_PATH = os.path.join(FONT_DIR, 'NotoSansTC-Regular.ttf')

def ensure_font():
    """下載並註冊中文字型"""
    if os.path.exists(FONT_PATH):
        try:
            pdfmetrics.registerFont(TTFont('ChineseFont', FONT_PATH))
            return True
        except:
            pass
    os.makedirs(FONT_DIR, exist_ok=True)
    # 使用 Google Fonts Noto Sans TC
    url = 'https://fonts.gstatic.com/s/notosanstc/v26/nKKF-GM_FYFRJvXzVXaAPe97P1KHynJSoA.woff2'
    # 備用：直接下載 TTF
    ttf_url = 'https://github.com/googlefonts/noto-cjk/raw/main/Sans/OTF/TraditionalChinese/NotoSansCJKtc-Regular.otf'
    try:
        # 嘗試從 GitHub 下載
        req = urllib.request.Request(ttf_url, headers={'User-Agent':'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = resp.read()
        with open(FONT_PATH.replace('.ttf','.otf'), 'wb') as f:
            f.write(data)
        pdfmetrics.registerFont(TTFont('ChineseFont', FONT_PATH.replace('.ttf','.otf')))
        return True
    except Exception as e:
        print(f"Font download failed: {e}")
        return False

# 啟動時嘗試載入字型
try:
    ensure_font()
    FONT_NAME = 'ChineseFont'
except:
    FONT_NAME = 'Helvetica'

def make_style(size=10, bold=False):
    return ParagraphStyle(
        'custom',
        fontName=FONT_NAME,
        fontSize=size,
        leading=size*1.4,
        wordWrap='CJK'
    )

def decode_image(b64str):
    """解碼 base64 圖片，回傳 PIL Image 物件的 BytesIO"""
    if ',' in b64str:
        b64str = b64str.split(',')[1]
    data = base64.b64decode(b64str)
    return io.BytesIO(data)

@app.route('/health', methods=['GET'])
def health():
    return jsonify({'status': 'ok'})

@app.route('/generate-pdf', methods=['POST'])
def generate_pdf():
    try:
        data = request.get_json()
        
        # 表單欄位
        contractor = data.get('contractor', '')
        req_date = data.get('req_date', '')
        work_date = data.get('work_date', '')
        cert_no = data.get('cert_no', '')
        cert_exp = data.get('cert_exp', '')
        load = data.get('load', '')
        area = data.get('area', '')
        content = data.get('content', '')
        op_name = data.get('op_name', '')
        op_cert = data.get('op_cert', '')
        rig_name = data.get('rig_name', '')
        rig_cert = data.get('rig_cert', '')
        machine_types = data.get('machine_types', [])
        other_machine = data.get('other_machine', '')
        
        # 圖片（base64）
        op_images = data.get('op_images', [])
        ri_images = data.get('ri_images', [])
        mc_images = data.get('mc_images', [])

        # 建立 PDF
        buf = io.BytesIO()
        doc = SimpleDocTemplate(
            buf,
            pagesize=A4,
            leftMargin=15*mm,
            rightMargin=15*mm,
            topMargin=15*mm,
            bottomMargin=15*mm
        )

        W = A4[0] - 30*mm  # 可用寬度
        story = []

        # === 標題 ===
        title_style = ParagraphStyle('title', fontName=FONT_NAME, fontSize=14, alignment=1, leading=20)
        proj_style = ParagraphStyle('proj', fontName=FONT_NAME, fontSize=11, leading=16)
        
        story.append(Paragraph('危險性機械進場申請', title_style))
        story.append(Spacer(1, 3*mm))
        story.append(Paragraph('工程名稱：高雄軟體園區第二園區第一棟大樓興建統包工程', proj_style))
        story.append(Spacer(1, 3*mm))

        cell = ParagraphStyle('cell', fontName=FONT_NAME, fontSize=10, leading=14, wordWrap='CJK')

        def p(text):
            return Paragraph(str(text), cell)

        # 機械種類勾選
        machine_map = {
            'c1': '1.移動式起重機', 'c1a': '輪型', 'c1b': '積載型', 'c1c': '履帶型',
            'c2': '2.固定式起重機', 'c3': '3.人自臂起重機',
            'c4': '4.營建用升降機', 'c5': '5.營建用提升機',
            'c6': '6.吊籠', 'c7': '7.簡易提升機', 'c8': f'8.其他（{other_machine}）'
        }

        def chk(key):
            return '■' if key in machine_types else '□'

        machine_text = (
            f"{chk('c1')} 1.移動式起重機：{chk('c1a')}輪型  {chk('c1b')}積載型  {chk('c1c')}履帶型\n"
            f"{chk('c2')} 2.固定式起重機\n"
            f"{chk('c3')} 3.人自臂起重機\n"
            f"{chk('c4')} 4.營建用升降機\n"
            f"{chk('c5')} 5.營建用提升機\n"
            f"{chk('c6')} 6.吊籠\n"
            f"{chk('c7')} 7.簡易提升機\n"
            f"{chk('c8')} 8.其他（{other_machine}）"
        )

        notes_text = (
            "1.須隨車配置安全帽，駕駛(或操作人員)離開車輛時，須戴安全帽並確實扣上帽扣。\n"
            "2.作業期間，承攬商須管制現場並防止非作業人員進入作業(半俓)區域內。\n"
            "3.駕駛(或操作人員)離開車輛時，須熄火及確實煞車，不得處於負載狀態。\n"
            "4.於車輛上作業期間，如有離地面2公尺以上時，須採取防墜措施。\n"
            "5.工程專案區域內，車輛限速20km/hr。\n"
            "6.作業前、中、後須填寫相關自主檢查表並簽名。"
        )

        vl_style = ParagraphStyle('vl', fontName=FONT_NAME, fontSize=10, leading=18, wordWrap='CJK')

        def vl(text):
            # 垂直文字改用換行模擬
            chars = list(text.replace('\u3000','').replace(' ',''))
            return Paragraph('<br/>'.join(chars), vl_style)

        # === 主表格 ===
        col1 = W*0.24
        col2 = W*0.26
        col3 = W*0.14
        col4 = W*0.36
        half = W/2

        table_data = [
            [p('申請作業承攬商'), p(contractor), p('申請日期'), p(req_date)],
            [p(f'作業日期：{work_date}'), '', '', ''],
            [p(f'合格證編號：{cert_no}'), '', p(f'合格證有效日期：{cert_exp}'), ''],
            [p(f'吊掛荷重：{load} t'), '', p(f'作業區域：{area}'), ''],
            [p(f'作業內容：\n{content}'), '', '', ''],
            [p(f'操作人姓名：{op_name}'), '', p(f'證照號碼：{op_cert}'), ''],
            [p(f'吊掛作業人員姓名：{rig_name}'), '', p(f'證照號碼：{rig_cert}'), ''],
            [vl('進場機械種類'), p(machine_text), '', ''],
            [vl('注意事項'), p(notes_text), '', ''],
            [p('承攬商申請人'), p('職業安全衛生人員'), p('工地負責人'), ''],
            [p(''), p(''), p(''), ''],
        ]

        col_widths = [col1, col2, col3, col4]

        main_table = Table(table_data, colWidths=col_widths, repeatRows=0)
        main_table.setStyle(TableStyle([
            ('FONT', (0,0), (-1,-1), FONT_NAME, 10),
            ('GRID', (0,0), (-1,-1), 0.5, colors.black),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('ALIGN', (0,9), (-1,9), 'CENTER'),
            # 合併跨欄
            ('SPAN', (0,1), (3,1)),   # 作業日期
            ('SPAN', (0,2), (1,2)),   # 合格證編號
            ('SPAN', (2,2), (3,2)),   # 合格證有效日期
            ('SPAN', (0,3), (1,3)),   # 吊掛荷重
            ('SPAN', (2,3), (3,3)),   # 作業區域
            ('SPAN', (0,4), (3,4)),   # 作業內容
            ('SPAN', (0,5), (1,5)),   # 操作人
            ('SPAN', (2,5), (3,5)),   # 證照
            ('SPAN', (0,6), (1,6)),   # 吊掛人員
            ('SPAN', (2,6), (3,6)),   # 證照
            ('SPAN', (1,7), (3,7)),   # 機械種類內容
            ('SPAN', (1,8), (3,8)),   # 注意事項內容
            ('SPAN', (0,9), (1,9)),   # 承攬商申請人
            ('SPAN', (2,9), (3,9)),   # 工地負責人
            ('SPAN', (0,10), (1,10)), # 簽名空白
            ('SPAN', (2,10), (3,10)),
            ('ROWBACKGROUND', (0,9), (-1,9), colors.white),
            ('MINROWHEIGHT', (0,10), (-1,10), 18*mm),
            ('MINROWHEIGHT', (0,4), (-1,4), 18*mm),
            ('MINROWHEIGHT', (0,7), (-1,7), 40*mm),
            ('MINROWHEIGHT', (0,8), (-1,8), 35*mm),
            ('VALIGN', (0,7), (0,8), 'MIDDLE'),
            ('ALIGN', (0,7), (0,8), 'CENTER'),
        ]))
        story.append(main_table)

        # === 證照頁 ===
        def add_image_page(title, subtitle, images):
            if not images:
                return
            story.append(Paragraph('', ParagraphStyle('pb', fontName=FONT_NAME, fontSize=1)))
            # 強制換頁
            from reportlab.platypus import PageBreak
            story.append(PageBreak())
            h1 = ParagraphStyle('h1', fontName=FONT_NAME, fontSize=14, leading=20)
            h2 = ParagraphStyle('h2', fontName=FONT_NAME, fontSize=10, leading=14, textColor=colors.grey)
            story.append(Paragraph(title, h1))
            story.append(Paragraph(subtitle, h2))
            story.append(Spacer(1, 4*mm))

            img_width = (W - 6*mm) / 2
            max_height = 100*mm

            # 兩欄並排
            pairs = [images[i:i+2] for i in range(0, len(images), 2)]
            for pair in pairs:
                row_imgs = []
                for b64 in pair:
                    try:
                        img_io = decode_image(b64)
                        img = Image(img_io, width=img_width, height=max_height)
                        img.hAlign = 'CENTER'
                        row_imgs.append(img)
                    except Exception as e:
                        row_imgs.append(p(f'圖片載入失敗'))
                while len(row_imgs) < 2:
                    row_imgs.append(p(''))
                img_table = Table([row_imgs], colWidths=[img_width+3*mm, img_width+3*mm])
                img_table.setStyle(TableStyle([
                    ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
                    ('ALIGN', (0,0), (-1,-1), 'CENTER'),
                    ('BOTTOMPADDING', (0,0), (-1,-1), 4*mm),
                ]))
                story.append(img_table)

        add_image_page('① 操作手證照', '技術士證 / 操作結業證書', op_images)
        add_image_page('② 指揮手證照', '技術士證 / 吊掛結業證書', ri_images)
        add_image_page('③ 機械檢驗合格證', '危險性機械合格證 / 定期檢查記錄', mc_images)

        doc.build(story)
        buf.seek(0)

        contractor_safe = contractor.replace('/', '_').replace('\\', '_') or '申請表'
        filename = f'危險性機械進場申請_{contractor_safe}.pdf'

        return send_file(
            buf,
            mimetype='application/pdf',
            as_attachment=True,
            download_name=filename
        )

    except Exception as e:
        import traceback
        return jsonify({'error': str(e), 'trace': traceback.format_exc()}), 500

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)
