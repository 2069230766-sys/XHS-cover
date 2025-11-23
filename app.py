import streamlit as st
from openai import OpenAI
from PIL import Image, ImageDraw, ImageFont
import requests
from io import BytesIO
import base64

# --- 1. 页面配置 (设置成宽屏，但我们会控制布局) ---
st.set_page_config(page_title="AI 爆款封面·专业版", page_icon="✨", layout="wide")

# --- CSS 美化魔法 (让界面变好看的关键) ---
# 这段代码会把右边的图强行变成手机比例，并加上阴影，看起来像手机界面
st.markdown("""
<style>
    .phone-frame {
        border: 8px solid #333;
        border-radius: 20px;
        box-shadow: 0 10px 25px rgba(0,0,0,0.3);
        overflow: hidden;
        max-width: 400px; /* 限制最大宽度，像手机一样 */
        margin: 0 auto;
    }
    .stButton>button {
        width: 100%; /* 按钮撑满 */
        border-radius: 8px;
        font-weight: bold;
    }
</style>
""", unsafe_allow_html=True)

# --- Session State 初始化 ---
if 'api_key' not in st.session_state:
    st.session_state.api_key = ""
if 'generated_image' not in st.session_state:
    st.session_state.generated_image = None
if 'img_prompt' not in st.session_state:
    st.session_state.img_prompt = ""

# --- 2. 顶部导航栏 & 密钥弹窗 ---
col_logo, col_btn = st.columns([6, 1])
with col_logo:
    st.title("✨ AI 封面工坊 Pro")
with col_btn:
    # 这是一个专门的弹窗按钮
    if st.button("🔑 密钥设置"):
        @st.dialog("配置引擎密钥")
        def setting_dialog():
            st.info("推荐使用硅基流动 (SiliconFlow) Key，FLUX 模型免费。")
            key_input = st.text_input("API Key", value=st.session_state.api_key, type="password")
            if st.button("保存"):
                st.session_state.api_key = key_input
                st.rerun()
        setting_dialog()

# --- 3. 核心布局：左边操作，右边预览 ---
# 分割比例：左边 1.2 (操作)，右边 1 (预览)
left_panel, right_panel = st.columns([1.2, 1])

# ================= 左侧：操作台 =================
with left_panel:
    st.caption("👈 左侧调整参数，👉 右侧实时预览")
    
    # 功能 Tab 切换
    tab_create, tab_ref = st.tabs(["🎨 创意生图", "📸 仿图 (抄作业)"])

    # --- 模式 A: 纯创意 ---
    with tab_create:
        prompt_input = st.text_area("画面描述 (中文)", height=100, 
                                   placeholder="例如：赛博朋克风格的招财猫，霓虹灯背景，高质感...",
                                   key="input_create")
        
    # --- 模式 B: 仿图 (Vision 能力) ---
    with tab_ref:
        st.info("上传一张你觉得好看的封面，AI 会分析它的风格并模仿。")
        ref_file = st.file_uploader("上传参考图", type=["jpg", "png", "jpeg"])
        if ref_file and st.button("👁️ 分析参考图风格"):
            if not st.session_state.api_key:
                st.error("请先点击右上角设置 Key！")
            else:
                # 调用视觉模型分析图片
                client = OpenAI(api_key=st.session_state.api_key, base_url="https://api.siliconflow.cn/v1")
                try:
                    with st.spinner("AI 正在观察这张图的构图和配色..."):
                        # 图片转 Base64
                        base64_image = base64.b64encode(ref_file.getvalue()).decode('utf-8')
                        
                        vision_response = client.chat.completions.create(
                            model="Qwen/Qwen2-VL-72B-Instruct", # 强大的视觉模型
                            messages=[
                                {
                                    "role": "user",
                                    "content": [
                                        {"type": "text", "text": "请详细描述这张图片的构图、风格、配色、主体和光影。用英文回答，作为一个绘画提示词(Prompt)。"},
                                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_image}"}}
                                    ]
                                }
                            ]
                        )
                        analyzed_prompt = vision_response.choices[0].message.content
                        st.session_state.img_prompt = analyzed_prompt
                        st.success("分析完成！已提取风格。")
                        st.text_area("提取到的风格 Prompt", value=analyzed_prompt, height=80)
                except Exception as e:
                    st.error(f"分析失败: {e}")

    # --- 通用：生成按钮 ---
    st.markdown("---")
    if st.button("🚀 生成底图 (FLUX引擎)", type="primary"):
        if not st.session_state.api_key:
            st.error("请先设置 Key 呀宝宝！")
        else:
            final_prompt = ""
            client = OpenAI(api_key=st.session_state.api_key, base_url="https://api.siliconflow.cn/v1")
            
            # 决定用哪个 Prompt
            if st.session_state.img_prompt:
                final_prompt = st.session_state.img_prompt # 用仿图的
            else:
                # 用创意的 (先翻译)
                with st.spinner("正在翻译提示词..."):
                    trans = client.chat.completions.create(
                        model="Qwen/Qwen2.5-7B-Instruct",
                        messages=[{"role": "user", "content": f"Translate to English prompt for image generation: {prompt_input}"}]
                    )
                    final_prompt = trans.choices[0].message.content

            # 画图
            try:
                with st.spinner("🎨 FLUX 正在渲染 (约5秒)..."):
                    img_res = client.images.generate(
                        model="black-forest-labs/FLUX.1-schnell",
                        prompt=f"{final_prompt} . High quality, vertical 3:4 aspect ratio, mobile wallpaper",
                        size="1024x1024",
                        n=1
                    )
                    # 下载并处理
                    dl_res = requests.get(img_res.data[0].url)
                    raw_img = Image.open(BytesIO(dl_res.content))
                    # 裁剪成 3:4
                    w, h = raw_img.size
                    new_w = int(h * 3 / 4)
                    left = (w - new_w) / 2
                    raw_img = raw_img.crop((left, 0, left + new_w, h))
                    
                    st.session_state.generated_image = raw_img
            except Exception as e:
                st.error(f"生成失败: {e}")

    # --- 文案编辑区 ---
    st.markdown("### ✍️ 文案排版")
    with st.expander("展开文案设置", expanded=True):
        title_text = st.text_input("主标题", "搞钱必备")
        subtitle_text = st.text_input("副标题", "AI 封面生成器")
        
        c1, c2 = st.columns(2)
        text_color = c1.color_picker("字色", "#FFFFFF")
        stroke_color = c2.color_picker("描边", "#FF0000")
        
        pos_y = st.slider("上下位置", 0, 100, 75)
        font_scale = st.slider("文字大小", 0.5, 2.0, 1.0)


# ================= 右侧：手机预览区 =================
with right_panel:
    st.markdown("#### 📱 效果预览")
    
    # 如果有图，就进行合成
    final_display = None
    
    if st.session_state.generated_image:
        # 合成逻辑
        img = st.session_state.generated_image.copy()
        draw = ImageDraw.Draw(img)
        W, H = img.size
        
        # 字体加载
        try:
            font_path = "C:/Windows/Fonts/msyh.ttc"
            size_t = int(W * 0.15 * font_scale)
            size_s = int(W * 0.07 * font_scale)
            font_t = ImageFont.truetype(font_path, size_t)
            font_s = ImageFont.truetype(font_path, size_s)
        except:
            font_t = ImageFont.load_default()
            font_s = ImageFont.load_default()

        # 绘制
        # 1. 主标题
        bbox = draw.textbbox((0,0), title_text, font=font_t)
        x = (W - bbox[2]) / 2
        y = (H * pos_y / 100) - bbox[3]
        stroke = int(size_t * 0.08)
        draw.text((x, y), title_text, font=font_t, fill=text_color, stroke_width=stroke, stroke_fill=stroke_color)
        
        # 2. 副标题
        bbox2 = draw.textbbox((0,0), subtitle_text, font=font_s)
        x2 = (W - bbox2[2]) / 2
        y2 = y + bbox[3] + 15
        draw.text((x2, y2), subtitle_text, font=font_s, fill=text_color, stroke_width=int(stroke*0.6), stroke_fill=stroke_color)
        
        final_display = img
    
    # --- 渲染手机框 ---
    if final_display:
        # 这一步是为了在网页上显示一个限制宽度的图
        st.image(final_display, caption="3:4 小红书比例", width=350) 
        
        # 下载按钮
        buf = BytesIO()
        final_display.save(buf, format="PNG")
        st.download_button("💾 保存封面", data=buf.getvalue(), file_name="cover_pro.png", mime="image/png", type="primary")
    else:
        # 空状态占位符
        st.markdown("""
        <div style="width:350px; height:460px; background-color:#eee; border-radius:20px; display:flex; align-items:center; justify-content:center; color:#999; border: 2px dashed #ccc;">
            预览区域<br>等待生成...
        </div>
        """, unsafe_allow_html=True)