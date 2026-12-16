import streamlit as st
import fitz  # PyMuPDF (PDF 이미지 추출용)
from PIL import Image
import io
from google import genai
from google.genai import types

# 1. 페이지 기본 설정
st.set_page_config(
    page_title="WEBGATE 링크드인 B2B 콘텐츠 생성기",
    page_icon="📢",
    layout="wide"
)

st.title("📢 WEBGATE 글로벌 링크드인(LinkedIn) B2B 콘텐츠 생성기")
st.markdown("국문 브로슈어(**PDF**)나 제품 특징을 입력하면, 해외 바이어용 **영문·일문 링크드인 포스트**, **엔지니어 기술 검수용 국문 역번역**, 그리고 **PDF 내 첨부용 이미지**를 한 번에 추출합니다.")

# 2. Gemini API 클라이언트 초기화
if "GEMINI_API_KEY" not in st.secrets:
    st.error("⚠️ Streamlit Secrets에 'GEMINI_API_KEY'가 설정되어 있지 않습니다.")
    st.stop()

client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])

# 3. PDF 내 주요 이미지 추출 함수
def extract_images_from_pdf(pdf_bytes, min_width=250, min_height=180):
    extracted = []
    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        seen_xrefs = set()
        for page_idx in range(len(doc)):
            page = doc[page_idx]
            for img_info in page.get_images(full=True):
                xref = img_info[0]
                if xref in seen_xrefs:
                    continue
                seen_xrefs.add(xref)
                base_img = doc.extract_image(xref)
                width = base_img.get("width", 0)
                height = base_img.get("height", 0)
                # 너무 작은 아이콘/불릿 이미지 제외
                if width >= min_width and height >= min_height:
                    img_bytes = base_img["image"]
                    ext = base_img["ext"]
                    extracted.append({
                        "page": page_idx + 1,
                        "width": width,
                        "height": height,
                        "ext": ext,
                        "bytes": img_bytes
                    })
    except Exception as e:
        st.warning(f"PDF 이미지 추출 중 일부 건너뜀: {e}")
    return extracted

# 4. 입력 폼 UI
with st.form("linkedin_form"):
    col1, col2 = st.columns([2, 1.5])
    with col1:
        product_name = st.text_input(
            "제품명 / 솔루션명 (필수)",
            placeholder="예: Webeye pro (Android 모바일 뷰어) 또는 불꽃감지 카메라"
        )
    with col2:
        category = st.selectbox(
            "제품군 / 핵심 포지셔닝",
            [
                "소프트웨어 / 모바일 뷰어 (Webeye pro, Webeye NX)",
                "특수 목적 카메라 (불꽃감지 Fire Detection / 열화상)",
                "한국산 전략 라인업 (NK 모델 / NDAA 준수 / 사이버보안)",
                "고화질 동축 / 아날로그 (EX-SDI / 5M AHD)",
                "가성비 IP 라인업 / 기타 신제품"
            ]
        )

    col3, col4 = st.columns([1.5, 2])
    with col3:
        target_lang = st.radio(
            "생성 언어 선택",
            ["영문 + 일문 동시 생성 (추천)", "영문 전용 (글로벌/미주/유럽/중동)", "일문 전용 (일본 거래선)"],
            horizontal=False
        )
    with col4:
        uploaded_pdf = st.file_uploader(
            "국문 브로슈어 / 안내서 PDF 업로드 (선택 - 업로드 시 내용 자동 분석 및 이미지 추출)",
            type=["pdf"]
        )

    manual_notes = st.text_area(
        "핵심 강조 포인트 / 추가 메모 (PDF가 없거나 특정 기능을 더 강조하고 싶을 때 입력)",
        placeholder="예: 기존 Webeye 앱 대비 클라우드 P2P 접속 안정성 대폭 개선, 직관적인 장비 리스트 UI, 안드로이드 최신 OS 지원 등",
        height=100
    )

    submitted = st.form_submit_button("✨ 링크드인 홍보 문구 & 검수본 생성하기", use_container_width=True)

# 5. 생성 실행
if submitted:
    if not product_name:
        st.warning("제품명 또는 솔루션명을 입력해 주세요.")
        st.stop()
    if not uploaded_pdf and not manual_notes.strip():
        st.warning("PDF 파일을 업로드하거나 핵심 강조 포인트를 최소 한 줄 이상 입력해 주세요.")
        st.stop()

    pdf_bytes = uploaded_pdf.read() if uploaded_pdf else None

    with st.spinner("브로슈어 분석, 해외 바이어용 링크드인 카피 작성 및 기술 검수용 역번역 생성 중..."):
        prompt = f"""
당신은 산업용 CCTV 및 영상보안 전문 제조사 **WEBGATE(웹게이트)**의 20년 경력 해외영업 및 글로벌 B2B 마케팅 총괄 담당자입니다.
제공된 [제품 정보], [브로슈어 PDF 내용], [담당자 강조 메모]를 바탕으로 해외 보안장비 유통사(Distributor)와 시스템 통합업체(SI)의 실무자·의사결정권자가 반응할 수 있는 고품질 **링크드인(LinkedIn) B2B 홍보 포스트**를 작성하세요.

[입력 정보]
- 제품/솔루션명: {product_name}
- 제품 포지셔닝: {category}
- 요청 언어 구성: {target_lang}
- 담당자 핵심 강조 메모: {manual_notes if manual_notes else "첨부된 PDF 브로슈어 내용 중심"}

[작성 원칙]
1. **B2B 전문성 & 가독성:** 링크드인 모바일 화면에서 첫 2~3줄(Hook)만 보고도 '더보기(...see more)'를 누르도록 업계의 실제 페인포인트(설치 편의성, 원격 유지보수 효율, 보안 규제 대응 등)를 짚으며 시작할 것.
2. **과장 광고 배제 & 스펙 정확성:** 브로슈어에 없는 수치나 기능을 절대 지어내지 말 것. 핵심 특장점은 불릿 포인트(• 또는 ✅)로 깔끔하게 정리할 것.
3. **행동 유도(CTA):** 포스팅 마지막에는 데모 문의, 파트너십 상담, 다운로드 링크 안내 등 B2B 바이어의 문의를 유도하는 문구와 관련 해시태그 6~8개를 포함할 것.

---
아래 목차에 맞춰 출력하세요 (요청 언어에 해당하지 않는 언어 섹션은 생략 가능하나, **기술 검수용 국문 역번역**은 반드시 포함할 것):

### 1. 🇺🇸 영문 LinkedIn 포스트 (Global / US / EU / MEA / Asia)
- 영문 본문 + B2B 해시태그

### 2. 🇯🇵 일문 LinkedIn 포스트 / 거래선 안내문 (Japan Market)
- 일본 B2B 비즈니스 매너에 맞춘 정중하고 신뢰감 있는 일문 본문 + 해시태그

### 3. 🇰🇷 사내 엔지니어 기술 검수용 국문 역번역 (Technical Review)
- 위에서 작성한 영문/일문 포스트의 핵심 내용을 연구소·기술지원 엔지니어가 기술적 오류나 용어 오역이 없는지 바로 확인할 수 있도록 직역에 가깝게 정리한 국문 대조본

### 4. 🖼️ 링크드인 첨부용 시각 자료(이미지) 구성 추천
- 브로슈어(또는 제품 특성) 기준으로, 포스팅과 함께 올렸을 때 B2B 바이어의 클릭률이 가장 높은 이미지 2~3컷 구성 추천 (예: 1번 메인 썸네일용 UI/제품 컷, 2번 핵심 기능 도식/장비 리스트 화면 등)
"""

        contents_payload = [prompt]
        if pdf_bytes:
            contents_payload.append(
                types.Part.from_bytes(data=pdf_bytes, mime_type="application/pdf")
            )

        try:
            response = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=contents_payload,
                config=types.GenerateContentConfig(temperature=0.4)
            )

            st.success("✅ 링크드인 B2B 콘텐츠 생성이 완료되었습니다!")
            st.markdown(response.text)

            st.download_button(
                label="📥 전체 문구(.md) 다운로드",
                data=response.text,
                file_name=f"LinkedIn_{product_name.replace(' ', '_')}.md",
                mime="text/markdown"
            )

            # PDF가 업로드된 경우 내부 이미지 추출 및 다운로드 갤러리 제공
            if pdf_bytes:
                st.divider()
                st.subheader("🖼️ 브로슈어 PDF에서 추출된 이미지 (링크드인 첨부용)")
                images = extract_images_from_pdf(pdf_bytes)
                if images:
                    st.caption(f"PDF에서 총 {len(images)}개의 주요 이미지를 추출했습니다. 필요한 이미지를 다운로드해 링크드인에 함께 첨부하세요.")
                    cols = st.columns(3)
                    for idx, img_data in enumerate(images):
                        with cols[idx % 3]:
                            pil_img = Image.open(io.BytesIO(img_data["bytes"]))
                            st.image(pil_img, caption=f"Page {img_data['page']} ({img_data['width']}x{img_data['height']})", use_container_width=True)
                            st.download_button(
                                label=f"⬇️ 이미지 #{idx+1} 저장",
                                data=img_data["bytes"],
                                file_name=f"{product_name.replace(' ', '_')}_p{img_data['page']}_{idx+1}.{img_data['ext']}",
                                mime=f"image/{img_data['ext']}",
                                key=f"img_dl_{idx}"
                            )
                else:
                    st.info("PDF 내부에서 별도로 분리 가능한 고해상도 비트맵 이미지를 찾지 못했습니다. (벡터 그래픽 위주 문서인 경우 PDF 뷰어에서 화면 캡처를 활용해 주세요.)")

        except Exception as e:
            st.error(f"콘텐츠 생성 중 오류가 발생했습니다: {e}")
