import json
import time

import streamlit as st
from streamlit.components.v1 import html

from ml_client import analyze_image, stream_recommendations, LLM_ERROR_PREFIX
from database import db_repo
from auth import current_user, log_action
from report_view import safe_float, render_recommendations, render_scores, render_penalties, copy_report
import storage
from upload import validate_image

# Страница «Анализ фото» (функционал продавца, доступен и администратору — F.03.02)
user = current_user()

# R.01.01: норматив времени ответа для файлов до 10 МБ
RESPONSE_LIMIT_S = 30.0


# Заголовок
st.markdown('<div class="app-title">📸 QualityJPG</div>', unsafe_allow_html=True)
st.markdown('<div class="app-subtitle">AI-анализ качества фото для маркетплейсов</div>', unsafe_allow_html=True)

uploaded_file = st.file_uploader("Загрузить фото", type=['jpg', 'jpeg', 'png'], label_visibility="collapsed")
# Streamlit 1.41 не поддерживает локализацию встроенной зоны загрузки.
html("""
<script>
function mount() {
  const uploader = window.parent.document.querySelector('[data-testid="stFileUploader"]');
  if (!uploader) { setTimeout(mount, 100); return; }
  function localize() {
    const hint = uploader.querySelector('[data-testid="stFileUploaderDropzoneInstructions"]');
    if (hint) {
      const title = Array.from(hint.querySelectorAll("*")).find(el => el.textContent.trim() === "Drag and drop file here");
      const limit = hint.querySelector("small");
      if (title) title.textContent = "Перетащите фото сюда";
      if (limit && limit.textContent.startsWith("Limit")) limit.textContent = "До 10 МБ · JPG или PNG";
    }
    const labels = new Map([
      ["Browse files", "Загрузить фото"],
      ["Drag and drop file here", "Перетащите фото сюда"],
      ["Remove file", "Удалить файл"],
    ]);
    const nodes = uploader.ownerDocument.createTreeWalker(uploader, NodeFilter.SHOW_TEXT);
    while (nodes.nextNode()) {
      const node = nodes.currentNode;
      const text = node.data.trim();
      if (labels.has(text)) node.data = labels.get(text);
      else if (/^Limit .* per file/.test(text)) node.data = "До 10 МБ · JPG или PNG";
      else if (/File must be .* or smaller/.test(text)) node.data = "Файл слишком большой. Максимум 10 МБ.";
      else if (/files? are not allowed|is not allowed/.test(text)) node.data = "Допустимы только JPG и PNG.";
    }
    for (const button of uploader.querySelectorAll("button[aria-label]")) {
      if (labels.has(button.ariaLabel)) button.ariaLabel = labels.get(button.ariaLabel);
    }
  }
  localize();
  const observer = new MutationObserver(localize);
  observer.observe(uploader, {childList:true, subtree:true, characterData:true});
  window.addEventListener("pagehide", () => observer.disconnect());
}
mount();
</script>
""", height=0)

# Сброс сессии при загрузке нового файла
if not uploaded_file:
    st.session_state.pop('upload_id', None)
elif st.session_state.get('upload_id') != uploaded_file.file_id:
    st.session_state['upload_id'] = uploaded_file.file_id
    st.session_state['analysis_result'] = None
    st.session_state['recs'] = None
    st.session_state['storage_filename'] = None
    st.session_state['db_analysis_id'] = None
if uploaded_file:
    is_valid, result = validate_image(uploaded_file)

    if not is_valid:
        st.error("⛔ " + result)
    else:
        img_array = result

        col1, col2 = st.columns([1.3, 0.7])

        with col1:
            st.image(img_array, channels="BGR", use_container_width=True)
            st.caption("📷 " + uploaded_file.name + " • " + str(img_array.shape[1]) + "×" + str(img_array.shape[0]) + " px")

        with col2:
            st.subheader("⚙️ Параметры анализа")
            st.write("Система проверит:")
            st.info("🔍 Резкость и смаз (ширина краёв)")
            st.info("💡 Экспозицию: темно, пересвет, засветка")
            st.info("📐 Композицию и заполнение кадра")
            st.info("🗂️ Качество файла: разрешение, сжатие, шум")

        try:
            # Если результаты ещё не посчитаны — считаем
            if st.session_state.get('analysis_result') is None:
                # 7.1: замер времени от загрузки до отчёта (R.01.01)
                started = time.perf_counter()
                with st.spinner("⏳ Нейросеть анализирует изображение..."):
                    # Оригинал сохраняется как есть, без перекодирования (шаг 3 диаграммы последовательностей)
                    storage_name = None
                    try:
                        result = analyze_image(uploaded_file.getvalue())
                    except Exception as ml_error:
                        # R.01.03: сбой ML-модуля не роняет приложение
                        result = {"error": "Не удалось проанализировать фото, попробуйте позже"}
                        print(f"Ошибка ML-модуля: {ml_error}")
                    if "error" not in result:
                        _, storage_name = storage.save_original(uploaded_file.name, uploaded_file.getvalue())
                        log_action('upload', f"{uploaded_file.name} → {storage_name}")
                    st.session_state['analysis_result'] = result
                    st.session_state['storage_filename'] = storage_name
                    if "error" in st.session_state['analysis_result']:
                        log_action('analysis_error', f"{uploaded_file.name}: {st.session_state['analysis_result']['error']}")
                st.session_state['timings'] = {
                    'started': started,
                    'cv_ms': int((time.perf_counter() - started) * 1000),
                }
                st.session_state['recs'] = None

            analysis_result = st.session_state['analysis_result']
            recs = st.session_state.get('recs')

            # Проверяем наличие ошибки
            if "error" in analysis_result:
                st.error("❌ " + analysis_result["error"])
                if st.button("Повторить анализ"):
                    st.session_state["analysis_result"] = None
                    st.rerun()
            else:
                # Рассчитываем итоговую оценку качества
                score_data = analysis_result['quality_score']

                st.markdown("---")
                st.subheader(" Результаты проверки")

                render_scores(score_data["score"], score_data["verdict"],
                              score_data.get("rule_score"), score_data.get("opinion_limit"))
                render_penalties(score_data["penalties"])
                with st.expander("Как получился балл и что такое GrabCut?"):
                    st.write("Начинаем с 10 баллов. Вычитаем штрафы за недостаточную резкость, свет, "
                             "расположение товара и качество файла. Для каждой группы есть предел, "
                             "чтобы несколько признаков одной проблемы не занизили оценку чрезмерно.")
                    if score_data.get("version") == 3:
                        limit = score_data["opinion_limit"]
                        rule = score_data["rule_score"]
                        st.write(f"По техническим правилам получено {rule:.1f} из 10.")
                        if limit is None:
                            st.write("Обнаружен ровный белый фон. Для такого каталожного фото "
                                     "пропускаем оценку естественных сцен.")
                        else:
                            st.write(f"Модель MUSIQ рассматривает фото в нескольких масштабах и оценивает "
                                     f"общее впечатление от качества. Её оценка по нашей шкале — {limit:.1f}. "
                                     f"Берём меньший балл ({min(rule, limit):.1f}), чтобы дважды не вычитать за смаз.")
                        st.write("Дополнительно проверяем блики, чёрные поля и возможную обрезку. "
                                 "Модель не знает, какой предмет вы продаёте.")
                    st.write("Для разрешения важны обе стороны. Если длинная сторона меньше 800 пикселей "
                             "или короткая меньше 600, при увеличении может не хватить деталей. "
                             "Поворот снимка не меняет этот штраф.")
                    st.write("Если хотя бы 70% пикселей по краям близки по цвету, ищем участки, отличающиеся от фона. Если выделить товар не удалось, "
                             "нейросеть YOLO предлагает рамку вокруг знакомого ей предмета.")
                    st.write("Когда подходящей рамки нет, GrabCut пробует отделить передний план от фона. "
                             "Он считает края снимка фоном и ищет внутри отличающиеся области по цвету "
                             "и границам. Например, ручка сумки в цвет ковра может остаться за рамкой. "
                             "Поэтому штраф за малое заполнение кадра для этого метода уменьшен вдвое.")

                # Метрики
                st.subheader(" Детальные метрики")

                # Первая строка: основные метрики
                m1, m2, m3, m4 = st.columns(4)
                m1.metric("Ширина краёв", f"{analysis_result.get('edge_width', 0):.2f} px",
                          help="Сколько пикселей занимает перепад яркости на краю. Резкое фото — до ~2.8 px, "
                               "размытое — от ~4 px.")
                m2.metric("Яркость", f"{analysis_result['brightness']:.0f}")
                m3.metric("Заполнение", f"{analysis_result['fill_rate']*100:.1f}%")
                m4.metric("Индекс чёткости", f"{analysis_result.get('sharpness_score', 0):.2f}")

                # Вторая строка: расширенные метрики резкости
                st.markdown("---")
                st.markdown("#### 🔬 Качество файла и объект")

                r1, r2, r3 = st.columns(3)
                r1.metric(
                    "Цифровой шум",
                    f"{analysis_result.get('noise_sigma', 0):.1f}",
                    help="Оценка шума по самым гладким участкам кадра. Норма — до 1.6."
                )
                jpeg_q = analysis_result.get('jpeg_quality') or 0
                r2.metric(
                    "Качество JPEG",
                    f"{jpeg_q:.0f}" if jpeg_q else "не JPEG",
                    help="Читается из таблиц квантования файла. Ниже ~55 заметны «квадратики» сжатия."
                )
                r3.metric(
                    "Как выделен объект",
                    "GrabCut" if analysis_result.get("subject_method") == "центральная область"
                    else analysis_result.get("subject_method", "—"),
                    help="Однородный фон / YOLO / центральная область (приблизительно) / не выделен."
                )

                # Третья строка: экспозиция
                st.markdown("#### 💡 Метрики экспозиции")

                e1, e2 = st.columns(2)
                e1.metric("Пересвет", f"{analysis_result.get('overexposed_pct', 0):.1f}%")
                e2.metric("Недосвет", f"{analysis_result.get('underexposed_pct', 0):.1f}%")

                if analysis_result['issues']:
                    st.warning("⚠️ Выявлено проблем: " + str(len(analysis_result['issues'])))
                    for issue in analysis_result['issues']:
                        st.text("• " + issue)
                else:
                    st.success("По измеренным параметрам явных дефектов не найдено.")

                # Рекомендации генерируются ПОСЛЕ показа первичного отчёта и выводятся потоком:
                # пользователь видит оценку и метрики сразу, а текст AI — по мере генерации
                timings = st.session_state.get('timings', {})
                if recs is None:
                    llm_started = time.perf_counter()
                    stream_box = st.empty()
                    with stream_box.container():
                        st.markdown('<h3 style="color:#4a9eff;">💡 Рекомендации AI формируются…</h3>',
                                    unsafe_allow_html=True)
                        recs = st.write_stream(stream_recommendations(analysis_result))
                    stream_box.empty()
                    st.session_state['recs'] = recs
                    timings['llm_ms'] = int((time.perf_counter() - llm_started) * 1000)
                    timings['total_ms'] = int((time.perf_counter() - timings.get('started', llm_started)) * 1000)
                    st.session_state['timings'] = timings
                    if LLM_ERROR_PREFIX in recs:
                        log_action('llm_error', f"{uploaded_file.name}: Ollama недоступна")

                if 'total_ms' in timings:
                    total_s = timings['total_ms'] / 1000
                    st.caption(f"⏱️ Первичный отчёт: {timings['cv_ms'] / 1000:.1f} с • "
                               f"Рекомендации AI: {timings['llm_ms'] / 1000:.1f} с • Всего: {total_s:.1f} с")
                    if timings['cv_ms'] > RESPONSE_LIMIT_S * 1000:
                        st.warning(f"⏱️ Время первичного анализа превысило норматив "
                                   f"{RESPONSE_LIMIT_S:.0f} с. Возможно, сервер перегружен — попробуйте позже.")

                if recs and st.session_state.get('db_analysis_id'):
                    st.success(f"✅ Результат сохранён в БД (ID: {st.session_state['db_analysis_id'][:8]}...)")
                elif recs:
                    # Сохранение результата в базу данных (один раз на анализ, а не на каждый rerun)
                    try:
                        export_data_for_db = {
                            'filename': uploaded_file.name,
                            'user_id': user['id'],
                            # Из session_state: локальная переменная не переживает rerun Streamlit
                            'storage_filename': st.session_state['storage_filename'],
                            'overall_score': score_data['score'],
                            'rule_score': score_data.get('rule_score'),
                            'opinion_limit': score_data.get('opinion_limit'),
                            'verdict': score_data['verdict'],
                            'metrics': {
                                'sharpness': {
                                    'acf_score': round(safe_float(analysis_result.get('acf_score')), 3),
                                    'laplacian_global': round(safe_float(analysis_result.get('laplacian_var')), 1),
                                    'laplacian_local_median': round(safe_float(analysis_result.get('median_laplacian')), 1),
                                    'sobel_gradient_variance': round(safe_float(analysis_result.get('sobel_var')), 1),
                                    'sharpness_index': round(safe_float(analysis_result.get('sharpness_score')), 2)
                                },
                                'exposure': {
                                    'brightness': round(safe_float(analysis_result.get('brightness')), 1),
                                    'overexposed_pct': round(safe_float(analysis_result.get('overexposed_pct')), 1),
                                    'underexposed_pct': round(safe_float(analysis_result.get('underexposed_pct')), 1)
                                },
                                'composition': {
                                    'fill_rate_pct': round(safe_float(analysis_result.get('fill_rate')) * 100, 1),
                                    'is_off_center': bool(analysis_result.get('is_off_center', False)),
                                    'object_found': bool(analysis_result.get('object_found', True))
                                }
                            },
                            'summary': {
                                'issues': analysis_result.get('issues', [])
                            },
                            'penalties': score_data.get('penalties', []),
                            'ai_recommendations': recs,
                            'timings': timings,
                            'file_info': {
                                'resolution': f"{img_array.shape[1]}x{img_array.shape[0]}",
                                'file_size_kb': round(uploaded_file.size / 1024, 1)
                            }
                        }

                        analysis_id = db_repo.save_analysis_result(export_data_for_db)
                        st.session_state['db_analysis_id'] = str(analysis_id)
                        log_action('analysis_ok', f"{uploaded_file.name}: {score_data['score']}/10 ({score_data['verdict']})", str(analysis_id))
                        st.success(f"✅ Результат сохранён в БД (ID: {str(analysis_id)[:8]}...)")

                    except Exception as db_error:
                        st.warning(f"⚠️ Не удалось сохранить в БД: {db_error}")

                if recs:
                    render_recommendations(recs)

                    # Переключатель формата копирования
                    st.markdown("### 📋 Копирование результатов")
                    export_format = st.radio(
                        "Выберите формат:",
                        options=["📝 Текст", "🔧 JSON"],
                        horizontal=True,
                        label_visibility="collapsed",
                        key="export_format_radio"
                    )

                    if export_format == "📝 Текст":
                        st.code(copy_report(recs, score_data["score"], score_data.get("rule_score"),
                                            score_data.get("opinion_limit")), language="text")
                        st.caption("📋 Скопируйте текст выше для использования в заметках")
                    else:
                        # Формируем JSON со всеми метриками
                        quality_score_data = analysis_result.get("quality_score", {})
                        if not isinstance(quality_score_data, dict):
                            quality_score_data = score_data

                        export_data = {
                            "summary": {
                                "rule_score": quality_score_data.get("rule_score"),
                                "opinion_limit": quality_score_data.get("opinion_limit"),
                                "quality_score": quality_score_data.get("score", 0),
                                "verdict": quality_score_data.get("verdict", ""),
                                "issues_count": len(analysis_result.get("issues", [])),
                                "issues": analysis_result.get("issues", [])
                            },
                            "metrics": {
                                "sharpness": {
                                    "acf_score": round(float(analysis_result.get("acf_score", 0)), 3),
                                    "laplacian_global": round(float(analysis_result.get("laplacian_var", 0)), 1),
                                    "laplacian_local_median": round(float(analysis_result.get("median_laplacian", 0)), 1),
                                    "sobel_gradient_variance": round(float(analysis_result.get("sobel_var", 0)), 1),
                                    "sharpness_index": round(float(analysis_result.get("sharpness_score", 0)), 2)
                                },
                                "exposure": {
                                    "brightness": round(float(analysis_result.get("brightness", 0)), 1),
                                    "overexposed_pct": round(float(analysis_result.get("overexposed_pct", 0)), 1),
                                    "underexposed_pct": round(float(analysis_result.get("underexposed_pct", 0)), 1)
                                },
                                "composition": {
                                    "fill_rate_pct": round(float(analysis_result.get("fill_rate", 0)) * 100, 1),
                                    "is_off_center": bool(analysis_result.get("is_off_center", False)),
                                    "object_found": bool(analysis_result.get("object_found", True))
                                }
                            },
                            "ai_recommendations": recs,
                            "file_info": {
                                "filename": uploaded_file.name,
                                "resolution": f"{img_array.shape[1]}x{img_array.shape[0]}",
                                "file_size_kb": round(uploaded_file.size / 1024, 1)
                            }
                        }

                        json_output = json.dumps(export_data, ensure_ascii=False, indent=2)
                        st.code(json_output, language="json")
                        st.caption("📋 Скопируйте JSON — удобно для интеграции с другими системами")

        except Exception as e:
            st.error("❌ Ошибка обработки: " + str(e))
