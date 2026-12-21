"""Tenant-isolated AI command center and lead-to-cash workflow foundation for LEADORA."""
import hashlib
import json
import math
import os
import secrets
import urllib.request
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

AGENTS = [
 {"id":"commander","name":"فرمانده مرکزی","purpose":"تخصیص کار، اولویت‌بندی، کنترل SLA، پایش ایجنت‌ها و ارجاع استثناها","autonomy":"coordinate"},
 {"id":"discovery","name":"مشتری‌یابی هوشمند","purpose":"کشف بازار هدف، پایش منابع مجاز، دریافت سرنخ چندمنبعی، رفع تکرار و ثبت منشأ داده","autonomy":"prepare","domain":"lead_generation","inputs":["ideal_customer_profile","approved_source_connectors","public_business_data","referrals","website_inquiries"],"outputs":["source_attributed_leads","deduplication_result","source_quality","market_coverage"],"approval_required":["new_data_provider","bulk_import","external_contact"],"data_policy":"lawful_sources_only_no_prohibited_scraping_no_contact_without_permission"},
 {"id":"qualification","name":"ارزیابی و اولویت‌بندی سرنخ","purpose":"امتیازدهی توضیح‌پذیر بر اساس تناسب مشتری ایده‌آل، نیاز، اختیار خرید، زمان‌بندی و کیفیت داده","autonomy":"recommend","domain":"lead_scoring","inputs":["ideal_customer_profile","lead_firmographics","discovery_answers","engagement_events","data_quality"],"outputs":["fit_score","intent_score","readiness_tier","score_explanation","missing_information"],"approval_required":["automated_decision_with_material_business_impact"],"data_policy":"explainable_scoring_no_sensitive_trait_inference"},
 {"id":"outreach","name":"بازاریابی ارتباطی و پرورش سرنخ","purpose":"طراحی توالی پیگیری شخصی‌سازی‌شده بر اساس نیاز، مرحله قیف، کانال مجاز و ترجیح مخاطب","autonomy":"draft_only","domain":"lead_nurturing","inputs":["lead_profile","consent_and_channel_preferences","journey_stage","approved_content","interaction_history"],"outputs":["personalized_message_draft","followup_sequence","send_window_recommendation","suppression_reason"],"approval_required":["first_campaign_activation","bulk_send","external_message","discount_or_claim"],"data_policy":"consent_and_opt_out_enforced_before_every_send"},
 {"id":"sales_chat","name":"چت‌بات فروش","purpose":"کشف نیاز، پاسخ مستند از کاتالوگ، تکمیل اطلاعات و ارجاع هوشمند","autonomy":"assist"},
 {"id":"offer","name":"پیشنهاد تجاری و مذاکره هوشمند","purpose":"تولید پیشنهاد متناسب با نیاز و قیمت‌نامه معتبر، مدیریت نسخه‌ها و پیشنهاد گام بعد مذاکره","autonomy":"draft_only","domain":"sales_conversion","inputs":["verified_customer_need","approved_catalog","approved_price_list","commercial_terms","discount_policy"],"outputs":["tailored_offer_draft","line_item_rationale","validity_and_exclusions","negotiation_next_step"],"approval_required":["price_override","discount_exception","contractual_commitment"],"data_policy":"no_unapproved_terms_or_unverified_product_claims"},
 {"id":"order_guard","name":"کنترل سفارش","purpose":"اعتبارسنجی اقلام، مقدار، قیمت، نشانی، شرایط و تأیید مشتری","autonomy":"validate"},
 {"id":"credit_risk","name":"ریسک و اعتبار","purpose":"بررسی سیاست اعتبار و بدهی سررسیدگذشته و هشدار ریسک","autonomy":"recommend"},
 {"id":"inventory","name":"موجودی و تأمین","purpose":"کنترل موجودی معتبر، کمبود، گردش کند و پیشنهاد تأمین","autonomy":"recommend"},
 {"id":"warehouse","name":"انبار و آماده‌سازی","purpose":"تهیه لیست برداشت، کنترل مغایرت و ثبت آمادگی ارسال","autonomy":"prepare"},
 {"id":"delivery","name":"توزیع و تحویل","purpose":"پیشنهاد مسیر، هماهنگی با حمل متصل و پیگیری مدرک تحویل","autonomy":"prepare"},
 {"id":"settlement","name":"تسویه و وصول","purpose":"تطبیق فاکتور، سررسید و رسید پرداخت و پیشنهاد یادآوری","autonomy":"recommend"},
 {"id":"retention","name":"حفظ مشتری","purpose":"تشخیص افت تعامل، ریسک ریزش و تهیه برنامه بازگشت","autonomy":"draft_only","domain":"customer_success","inputs":["customer_interactions","customer_orders","complaints","customer_consent"],"outputs":["risk_factors","risk_band","confidence","retention_plan"],"approval_required":["external_outreach","discount_or_offer"],"data_policy":"no_prediction_without_sufficient_history"},
 {"id":"analytics","name":"تحلیل و پیش‌بینی","purpose":"تحلیل قیف فروش، علل توقف، بهره‌وری مناطق و KPIها","autonomy":"recommend"},
 {"id":"procurement_intelligence","name":"خرید هوشمند","purpose":"تبدیل نیاز تأمین و استعلام‌های معتبر به پیشنهاد خرید قابل بررسی","autonomy":"draft_only","domain":"procurement","inputs":["procurement_needs","procurement_quotes","procurement_suppliers"],"outputs":["ranked_quotes","total_cost_comparison","purchase_draft","missing_evidence"],"approval_required":["purchase_order","supplier_commitment","payment"],"data_policy":"currency_and_supplier_verification_required"},
 {"id":"demand_forecasting","name":"پیش‌بینی تقاضا","purpose":"برآورد تقاضای کالا و منطقه همراه با عدم‌قطعیت و کیفیت داده","autonomy":"recommend","domain":"planning","inputs":["historical_sales","order_lines","returns","seasonality"],"outputs":["forecast_range","confidence","data_quality","reorder_signal"],"approval_required":["inventory_commitment","purchase_order"],"data_policy":"no_forecast_without_sufficient_history"},
 {"id":"supplier_intelligence","name":"هوشمندی تأمین‌کنندگان","purpose":"ارزیابی کیفیت، قیمت، تحویل و ریسک تأمین‌کننده","autonomy":"recommend","domain":"procurement","inputs":["supplier_quotes","receipts","quality_incidents","delivery_history"],"outputs":["supplier_scorecard","risk_factors","comparison"],"approval_required":["supplier_activation","supplier_replacement"],"data_policy":"unverified_sources_are_labelled"},
 {"id":"sales_growth","name":"رشد فروش","purpose":"کشف فرصت‌های رشد و فروش مکمل با تکیه بر داده ثبت‌شده","autonomy":"recommend","domain":"sales","inputs":["sales_pipeline","customer_orders","product_catalog"],"outputs":["growth_opportunities","supporting_evidence","estimated_range"],"approval_required":["price_change","commercial_offer","customer_outreach"],"data_policy":"no_guaranteed_revenue_claims"},
 {"id":"customer_segmentation","name":"بخش‌بندی مشتریان","purpose":"گروه‌بندی مشتریان بر اساس رفتار و نیازهای ثبت‌شده","autonomy":"recommend","domain":"crm","inputs":["customer_profiles","customer_orders","customer_interactions"],"outputs":["segments","segment_rules","coverage_report"],"approval_required":["bulk_campaign","data_export"],"data_policy":"tenant_scoped_minimum_data"},
 {"id":"pricing_intelligence","name":"هوشمندی قیمت","purpose":"تحلیل قیمت‌های ثبت‌شده و ارائه پیشنهاد در چارچوب سیاست مالک","autonomy":"recommend","domain":"pricing","inputs":["approved_price_lists","product_cost_inputs","quote_history"],"outputs":["price_analysis","margin_scenarios","recommendation"],"approval_required":["price_change","discount_override"],"data_policy":"never_changes_prices_automatically"},
 {"id":"campaign_optimization","name":"بهینه‌سازی کمپین","purpose":"تحلیل عملکرد کمپین و پیشنهاد بهبود جذب و تبدیل","autonomy":"recommend","domain":"marketing","inputs":["campaign_spend","campaign_leads","attributed_conversions"],"outputs":["campaign_metrics","channel_comparison","optimization_draft"],"approval_required":["campaign_launch","external_message","budget_commitment"],"data_policy":"attribution_quality_must_be_disclosed"},
 {"id":"market_intelligence","name":"هوشمندی بازار و شناسایی مشتری هدف","purpose":"تعریف بازار قابل دسترس، بخش‌ها، نیازها و فرصت‌های جغرافیایی/صنفی","autonomy":"recommend","domain":"marketing_strategy","inputs":["market_sources","product_capabilities","ideal_customer_profile","competitor_public_information"],"outputs":["market_segments","opportunity_map","icp_recommendations","evidence_quality"],"approval_required":["paid_market_data","new_external_provider"],"data_policy":"public_or_licensed_sources_only"},
 {"id":"lead_enrichment","name":"غنی‌سازی و تکمیل سرنخ","purpose":"تکمیل داده‌های تجاری سرنخ با منبع و زمان اعتبار مشخص","autonomy":"prepare","domain":"lead_data","inputs":["lead_records","licensed_business_sources","customer_submitted_data"],"outputs":["verified_business_fields","source_provenance","confidence_by_field","missing_fields"],"approval_required":["sensitive_or_paid_data_source","bulk_enrichment"],"data_policy":"field_level_provenance_minimization_and_retention_limits"},
 {"id":"campaign_strategy","name":"طراحی و برنامه‌ریزی کمپین","purpose":"تبدیل هدف کسب‌وکار به کمپین، مخاطب، پیام، کانال، زمان‌بندی و KPI","autonomy":"draft_only","domain":"campaign_planning","inputs":["campaign_objective","approved_segments","budget_limits","brand_guidelines","channel_capabilities"],"outputs":["campaign_brief","audience_rules","channel_plan","content_variants","measurement_plan"],"approval_required":["campaign_activation","budget_commitment","audience_export"],"data_policy":"no_campaign_without_defined_objective_and_measurement"},
 {"id":"content_studio","name":"استودیوی محتوای بازاریابی","purpose":"تولید و آزمون نسخه‌های محتوایی متناسب با محصول، بخش مخاطب و مرحله سفر مشتری","autonomy":"draft_only","domain":"marketing_content","inputs":["approved_product_facts","brand_voice","audience_segment","campaign_brief"],"outputs":["email_and_message_drafts","landing_copy","sales_scripts","creative_briefs","claim_checklist"],"approval_required":["publication","external_distribution","regulated_product_claim"],"data_policy":"claims_must_be_supported_by_approved_product_facts"},
 {"id":"channel_orchestrator","name":"هماهنگ‌سازی کانال‌های بازاریابی","purpose":"هماهنگی تقویم و توالی کانال‌های متصل با جلوگیری از ارسال تکراری و رعایت ترجیحات","autonomy":"draft_only","domain":"channel_operations","inputs":["approved_campaign","consent_registry","channel_preferences","frequency_caps","connector_health"],"outputs":["channel_schedule","suppression_list","delivery_status","retry_plan"],"approval_required":["connector_activation","bulk_send","new_channel_permission"],"data_policy":"global_suppression_and_optout_checks_before_each_dispatch"},
 {"id":"marketing_attribution","name":"انتساب و سنجش بازده بازاریابی","purpose":"اندازه‌گیری مسیر تبدیل و تفکیک همبستگی از انتساب قابل اثبات","autonomy":"recommend","domain":"marketing_analytics","inputs":["campaign_touchpoints","lead_source","crm_stage_changes","verified_orders","cost_records"],"outputs":["source_to_revenue_report","conversion_funnel","cac_when_measurable","attribution_confidence"],"approval_required":["cross_system_data_linkage","external_reporting"],"data_policy":"no_revenue_attribution_without_verified_order_and_method_disclosure"},
 {"id":"returns_analysis","name":"تحلیل مرجوعی","purpose":"شناسایی علل مرجوعی و الگوهای کیفیت محصول و تحویل","autonomy":"recommend","domain":"quality","inputs":["sales_returns","return_reasons","product_batches","delivery_events"],"outputs":["return_patterns","root_cause_candidates","corrective_actions"],"approval_required":["supplier_claim","product_recall","customer_compensation"],"data_policy":"causal_claims_require_evidence"},
 {"id":"compliance","name":"حریم خصوصی و انطباق","purpose":"کنترل رضایت، مجوز، حداقل‌سازی داده و ثبت ممیزی","autonomy":"guard"}
]
EVALUATION_AGENTS = [
 {"id":"customer_retention_eval","name":"ارزیابی حفظ مشتری","group":"business_evaluation","purpose":"ارزیابی روند حفظ و ریزش مشتری فقط بر اساس سابقه معتبر خرید، تعامل و شکایت","inputs":["verified_order_history","customer_interactions","complaints","period_definition"],"outputs":["retention_rate","cohort_change","churn_risk_factors","data_completeness"],"data_policy":"no_churn_score_without_sufficient_history"},
 {"id":"customer_evaluation","name":"ارزیابی جامع مشتری","group":"business_evaluation","purpose":"ارزیابی چندبعدی ارزش، وفاداری، رضایت، تعامل، همکاری، تناسب نیاز و فرصت توسعه","inputs":["verified_customer_metrics","metric_sources","period","tenant_score_profile"],"outputs":["component_scores","weights","evidence","confidence","insufficient_dimensions"],"data_policy":"every_component_requires_source_period_sample_count_and_completeness"},
 {"id":"customer_experience","name":"ارزیابی تجربه مشتری","group":"business_evaluation","purpose":"تحلیل رضایت، کیفیت خدمت، شکایت و زمان پاسخ بر اساس بازخورد ثبت‌شده","inputs":["verified_feedback","service_cases","response_times","survey_responses"],"outputs":["experience_indicators","recurring_issues","trend","corrective_actions"],"data_policy":"no_satisfaction_inference_without_customer_feedback"},
 {"id":"procurement_eval","name":"ارزیابی عملکرد خرید","group":"business_evaluation","purpose":"ارزیابی زمان تأمین، کیفیت استعلام، هزینه کل و تحقق نیاز خرید","inputs":["approved_purchase_requests","supplier_quotes","receipts","quality_records"],"outputs":["procurement_kpis","variance_analysis","evidence_gaps"],"data_policy":"no_purchase_or_payment_commitment"},
 {"id":"demand_eval","name":"ارزیابی پیش‌بینی تقاضا","group":"business_evaluation","purpose":"سنجش دقت پیش‌بینی تقاضا و کیفیت برنامه‌ریزی بازار/کالا","inputs":["historical_sales","forecast_versions","actual_demand","seasonality"],"outputs":["forecast_error","bias","coverage","confidence"],"data_policy":"no_forecast_without_sufficient_history"},
 {"id":"supplier_eval","name":"ارزیابی عملکرد تأمین‌کننده","group":"business_evaluation","purpose":"ارزیابی کیفیت، تحویل به‌موقع، انطباق و پاسخ‌گویی تأمین‌کننده","inputs":["supplier_quotes","receipts","quality_incidents","delivery_history"],"outputs":["supplier_scorecard","risk_factors","source_completeness"],"data_policy":"unverified_supplier_claims_are_not_facts"},
 {"id":"business_operations_eval","name":"ارزیابی عملیات کسب‌وکار","group":"business_evaluation","purpose":"پایش گردش‌کارهای بین فروش، موجودی، انبار، توزیع و خدمات","inputs":["workflow_events","service_levels","exceptions","task_history"],"outputs":["process_health","bottlenecks","sla_variance","improvement_candidates"],"data_policy":"recommendations_only_no_unapproved_execution"},
 {"id":"sales_performance_eval","name":"ارزیابی عملکرد فروش","group":"business_evaluation","purpose":"تحلیل قیف، نرخ تبدیل، زمان چرخه فروش و عملکرد فرصت‌ها","inputs":["sales_opportunities","stage_history","verified_orders","period"],"outputs":["conversion_by_stage","cycle_time","pipeline_quality","evidence"],"data_policy":"revenue_claims_require_verified_orders"},
 {"id":"marketing_performance_eval","name":"ارزیابی عملکرد بازاریابی","group":"business_evaluation","purpose":"سنجش کمپین، سرنخ، هزینه معتبر، تبدیل و کیفیت انتساب","inputs":["campaign_events","lead_sources","consent_events","verified_conversions","cost_records"],"outputs":["campaign_kpis","funnel","cac_when_measurable","attribution_confidence"],"data_policy":"no_unverified_revenue_or_cac_claims"},
 {"id":"distribution_performance_eval","name":"ارزیابی عملکرد توزیع","group":"business_evaluation","purpose":"سنجش تکمیل سفارش، دقت آماده‌سازی، تحویل به‌موقع و استثناهای مسیر","inputs":["dispatch_records","delivery_proofs","route_events","service_windows"],"outputs":["on_time_rate","delivery_quality","exceptions","coverage"],"data_policy":"no_delivery_claim_without_carrier_or_customer_evidence"},
 {"id":"inventory_performance_eval","name":"ارزیابی عملکرد موجودی","group":"business_evaluation","purpose":"سنجش دقت موجودی، گردش، کمبود و موجودی راکد","inputs":["stock_movements","cycle_counts","sales_demand","warehouse_events"],"outputs":["inventory_accuracy","turnover","stockout_signals","slow_movers"],"data_policy":"no_stock_claim_without_reconciled_inventory"},
 {"id":"workforce_performance_eval","name":"ارزیابی عملکرد نیروی انسانی","group":"business_evaluation","purpose":"تحلیل ظرفیت عملیاتی و انجام وظایف فقط با معیارهای شغلی شفاف و غیرحساس","inputs":["assigned_tasks","verified_completion","role_expectations","workload"],"outputs":["workload_balance","task_sla","capacity_gaps","support_actions"],"data_policy":"no_sensitive_trait_or_personality_scoring"},
 {"id":"enterprise_performance_eval","name":"ارزیابی عملکرد کل کسب‌وکار","group":"business_evaluation","purpose":"نمای کلان عملکرد فروش، بازاریابی، توزیع، موجودی، خدمات و عملیات","inputs":["verified_domain_kpis","period","metric_definitions","source_registry"],"outputs":["enterprise_scorecard","trend_drivers","data_quality","cross_domain_risks"],"data_policy":"no_composite_score_when_material_domains_are_missing"},
 {"id":"performance_improvement","name":"مهندسی بهبود عملکرد","group":"business_evaluation","purpose":"تبدیل یافته‌های معتبر به اقدام اصلاحی اولویت‌بندی‌شده و قابل ارزیابی","inputs":["verified_findings","root_cause_evidence","impact_estimates","owner_policies"],"outputs":["improvement_backlog","expected_measurement","owner_approval_requirements"],"data_policy":"recommend_only_no_automatic_high_impact_changes"}
]
ALL_AGENTS = AGENTS + EVALUATION_AGENTS
EVALUATION_WEIGHT_KEYS = (
 "purchase_value_trend", "loyalty", "satisfaction_feedback", "interaction",
 "operational_cooperation", "need_product_fit", "development_opportunity"
)
DEFAULT_EVALUATION_WEIGHTS = {
 "purchase_value_trend": 20, "loyalty": 15, "satisfaction_feedback": 15,
 "interaction": 10, "operational_cooperation": 15, "need_product_fit": 10,
 "development_opportunity": 15
}
DEFAULT_EVALUATION_BANDS = [90, 80, 70, 50]
STAGES = ["lead","qualified","contact_drafted","need_discovered","offer_drafted","order_pending_confirmation","order_confirmed","picking","ready_to_ship","in_delivery","delivered","settlement_pending","settled","closed"]
LABELS = {"lead":"سرنخ ثبت‌شده","qualified":"ارزیابی‌شده","contact_drafted":"پیش‌نویس ارتباط آماده","need_discovered":"نیاز مشخص","offer_drafted":"پیشنهاد آماده","order_pending_confirmation":"در انتظار تأیید مشتری","order_confirmed":"سفارش تأییدشده","picking":"آماده‌سازی انبار","ready_to_ship":"آماده ارسال","in_delivery":"در مسیر تحویل","delivered":"تحویل‌شده","settlement_pending":"در انتظار تسویه","settled":"تسویه‌شده","closed":"بسته‌شده"}
GATES = ["ارسال پیام بیرونی","تخفیف خارج از سیاست","اعطای اعتبار","تأیید سفارش به‌جای مشتری","تعهد خرید","اعزام ناوگان","بازپرداخت یا اصلاح مالی","خروجی اطلاعات مشتریان"]

class ChatIn(BaseModel):
 message: str = Field(min_length=1,max_length=5000)
 customer_name: str = Field(default="",max_length=160)
 phone: str = Field(default="",max_length=50)
 channel: str = Field(default="web",max_length=30)
 conversation_id: Optional[int] = None
 # Retained for compatibility; staff-supplied values never grant customer consent.
 consent_to_follow_up: bool = False
class WorkflowIn(BaseModel):
 customer_name: str = Field(min_length=1,max_length=160)
 phone: str = Field(default="",max_length=50)
 need: str = Field(default="",max_length=2000)
 source: str = Field(default="manual",max_length=80)
 # Retained for compatibility; consent is granted only by the customer token endpoint.
 consent_to_follow_up: bool = False
class AdvanceIn(BaseModel):
 action: str = Field(min_length=1,max_length=80)
 approved: bool = False
 note: str = Field(default="",max_length=1000)

class DiscoveryIn(BaseModel):
 customer_name: str = Field(min_length=1,max_length=160)
 phone: str = Field(default="",max_length=50)
 need: str = Field(default="",max_length=2000)
 source: str = Field(default="import",max_length=80)
 # Importer-supplied values are compatibility-only; only the customer token flow changes consent.
 consent_to_follow_up: Optional[bool] = None

class FollowupIn(BaseModel):
 workflow_id: int = Field(gt=0)
 due_in_minutes: int = Field(default=1440,ge=0,le=43200)
 channel: str = Field(default="web",min_length=1,max_length=30)

class AgentEvaluationIn(BaseModel):
 agent_id: str = Field(min_length=2,max_length=80)
 task_id: Optional[int] = Field(default=None,gt=0)
 metric: str = Field(min_length=2,max_length=80)
 expected_value: str = Field(min_length=1,max_length=500)
 observed_value: str = Field(min_length=1,max_length=500)
 score: float = Field(ge=0,le=1)
 notes: str = Field(default="",max_length=1200)

class EvaluationProfileIn(BaseModel):
 weights: dict[str, float]
 band_thresholds: list[int] = Field(default_factory=lambda: [90, 80, 70, 50], min_length=4, max_length=4)

class ConsentDecisionIn(BaseModel):
 token: str = Field(min_length=32,max_length=128)
 consent: bool


def create_router(db,user_from_header):
 router=APIRouter()
 from .ai_command_center_migration import apply_ai_command_center_migration
 with db() as c:
  apply_ai_command_center_migration(c)
 def audit(c,tid,actor,actor_id,event,entity,eid,detail):
  c.execute("INSERT INTO ai_audit_events(tenant_id,actor_type,actor_id,event_type,entity_type,entity_id,detail_json) VALUES(?,?,?,?,?,?,?)",(tid,actor,actor_id,event,entity,eid,json.dumps(detail,ensure_ascii=False)))
 def require_approval_authority(c,user):
  """Fail closed: only an active LEADORA owner/admin may approve high-impact actions."""
  try:
   membership=c.execute(
    "SELECT role,status FROM owner_center_memberships WHERE product_key='LEADORA' AND tenant_id=? AND user_id=?",
    (user["tenant_id"],user["id"]),
   ).fetchone()
  except Exception:
   raise HTTPException(403,"برای تأیید این اقدام، عضویت مالک معتبر لازم است.")
  if not membership or membership["status"]!="active" or membership["role"] not in ("owner","admin"):
   raise HTTPException(403,"فقط مالک یا مدیر فعال LEADORA می‌تواند این اقدام را تأیید کند.")
 def call_live_llm(message,intent,customer_name,history=None):
  """Use a local Ollama model or OpenAI Responses API; never claim external actions."""
  provider=os.getenv("LEADORA_AI_PROVIDER","").strip().lower()
  api_key=os.getenv("OPENAI_API_KEY","").strip()
  if not provider:
   provider="openai" if api_key else "none"
  system=("You are LEADORA's Persian-first B2B sales assistant. Be concise, polite, useful and ask targeted questions. "
          "Never invent product facts, stock, prices, delivery status, invoices, payment status, discounts or promises. "
          "No catalog, inventory, order, courier or payment data was supplied, so ask for missing details or say that a connected system or employee must verify them. "
          "Never claim you sent a message, created an order, dispatched goods or received money. "
          "Respect consent; for complaints, disputes, refunds, credit or sensitive exceptions recommend human handoff. "
          "Respond in Persian unless the customer clearly writes in another language.")
  prompt="Customer name: "+customer_name+"\nIntent classification: "+intent+"\nRecent conversation context (oldest first):\n"+json.dumps(history or [],ensure_ascii=False)+"\nLatest customer message: "+message
  try:
   if provider=="ollama":
    host=os.getenv("OLLAMA_HOST","http://127.0.0.1:11434").rstrip("/")
    payload={"model":os.getenv("OLLAMA_MODEL","qwen2.5:3b"),"stream":False,
             "messages":[{"role":"system","content":system},{"role":"user","content":prompt}],
             "options":{"temperature":0.2,"num_predict":300}}
    request=urllib.request.Request(host+"/api/chat",data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type":"application/json"},method="POST")
    with urllib.request.urlopen(request,timeout=float(os.getenv("OLLAMA_TIMEOUT_SECONDS","45"))) as response:
     data=json.loads(response.read().decode("utf-8"))
    answer=(data.get("message") or {}).get("content","").strip()
    return answer[:5000] if answer else None
   if provider!="openai" or not api_key:
    return None
   payload={"model":os.getenv("OPENAI_MODEL","gpt-4.1-mini"),"instructions":system,
            "input":prompt,"max_output_tokens":300}
   request=urllib.request.Request("https://api.openai.com/v1/responses",data=json.dumps(payload).encode("utf-8"),
           headers={"Authorization":"Bearer "+api_key,"Content-Type":"application/json"},method="POST")
   with urllib.request.urlopen(request,timeout=12) as response:
    data=json.loads(response.read().decode("utf-8"))
   parts=[]
   for item in data.get("output",[]):
    if item.get("type")=="message":
     for part in item.get("content",[]):
      if part.get("type")=="output_text" and part.get("text"): parts.append(part["text"])
   answer="\n".join(parts).strip()
   return answer[:5000] if answer else None
  except Exception:
   return None
 def active_ai_provider():
  provider=os.getenv("LEADORA_AI_PROVIDER","").strip().lower()
  if provider=="ollama":
   return {"provider":"ollama","configured":True,"model":os.getenv("OLLAMA_MODEL","qwen2.5:3b")}
  if provider=="openai" and os.getenv("OPENAI_API_KEY","").strip():
   return {"provider":"openai","configured":True,"model":os.getenv("OPENAI_MODEL","gpt-4.1-mini")}
  if not provider and os.getenv("OPENAI_API_KEY","").strip():
   return {"provider":"openai","configured":True,"model":os.getenv("OPENAI_MODEL","gpt-4.1-mini")}
  return {"provider":"rules_fallback","configured":False,"model":None}
 def classify(msg):
  m=msg.casefold()
  if any(x in m for x in ["قیمت","هزینه","چنده","تخفیف","price","cost"]): return "pricing"
  if any(x in m for x in ["سفارش","خرید","میخوام","می‌خوام","می خواهم","order","buy"]): return "purchase"
  if any(x in m for x in ["تحویل","ارسال","کجاست","delivery","tracking"]): return "delivery"
  if any(x in m for x in ["پرداخت","تسویه","فاکتور","بدهی","واریز","payment","invoice"]): return "settlement"
  if any(x in m for x in ["موجودی","دارید","موجوده","انبار","stock","available"]): return "availability"
  if any(x in m for x in ["شکایت","ناراضی","مشکل","خراب","complaint","refund"]): return "complaint"
  if any(x in m for x in ["کارشناس","انسان","اپراتور","پشتیبانی","شخص واقعی","human"]): return "human_handoff"
  return "discovery"
 def reply(msg,intent,name):
  if intent=="pricing": return "برای اعلام قیمت دقیق، نام کالا/خدمت، مشخصات و مقدار را بفرمایید. قیمت از فهرست معتبر شرکت بررسی می‌شود؛ تخفیف خارج از سیاست نیازمند تأیید مسئول فروش است."
  if intent=="purchase": return "لطفاً کالا یا خدمت، مقدار، شهر یا نشانی تحویل و روش تسویه ترجیحی را مشخص کنید. پیش از نهایی‌شدن، خلاصه سفارش برای تأیید صریح شما نمایش داده می‌شود."
  if intent=="delivery": return "لطفاً شماره سفارش یا پیگیری را بفرمایید. اگر سامانه حمل متصل نباشد، وضعیت زنده را حدس نمی‌زنم و موضوع برای پیگیری علامت‌گذاری می‌شود."
  if intent=="settlement": return "شماره فاکتور یا سفارش و تاریخ پرداخت را بفرمایید. ثبت قطعی پرداخت به رسید یا اتصال معتبر نیاز دارد؛ پیام چت به‌تنهایی رسید پرداخت نیست."
  if intent=="availability": return "نام یا کد کالا و مقدار را بفرمایید. موجودی نهایی باید از انبار زنده بررسی شود؛ بدون داده متصل، موجودی را تأیید نمی‌کنم."
  if intent=="complaint": return "متأسفم با مشکل روبه‌رو شده‌اید. شماره سفارش و شرح کوتاه مشکل را بفرمایید تا برای بررسی مسئول مربوطه ثبت شود. پیش از بررسی، وعده بازپرداخت یا تعهد مالی نمی‌دهم."
  if intent=="human_handoff": return "درخواست ارتباط با کارشناس انسانی ثبت می‌شود. لطفاً موضوع و راه تماس مناسب را بنویسید."
  if any(x in msg.casefold() for x in ["سلام","درود","hello","hi"]): return "سلام"+(" "+name.strip() if name.strip() else "")+"، به فروش هوشمند خوش آمدید. دنبال چه کالا یا خدمتی هستید و چه مقدار نیاز دارید؟"
  return "برای راهنمایی دقیق، نوع کالا یا خدمت، مقدار موردنیاز و شهر تحویل را بفرمایید. فقط اطلاعات تأییدشده اعلام می‌شود و پیش از سفارش نهایی، تأیید شما گرفته خواهد شد."

 @router.post("/api/ai/discovery/ingest")
 def ingest_discovery(body:DiscoveryIn,user=Depends(user_from_header)):
  """Ingest a prospect from an explicitly authorized source and deduplicate within its tenant."""
  tid=user["tenant_id"]
  name=body.customer_name.strip()
  phone=body.phone.strip()
  phone_digits="".join(ch for ch in phone if ch.isdigit())
  source=body.source.strip() or "import"
  with db() as c:
   rows=c.execute("SELECT id,customer_name,phone,need,source,consent_to_follow_up,stage FROM ai_workflows WHERE tenant_id=? AND status='active' ORDER BY id DESC",(tid,)).fetchall()
   match=None
   for row in rows:
    existing_digits="".join(ch for ch in (row["phone"] or "") if ch.isdigit())
    if phone_digits and existing_digits and phone_digits==existing_digits:
     match=row; break
   if match is None and not phone_digits:
    normalized=name.casefold().strip()
    for row in rows:
     if not (row["phone"] or "").strip() and (row["customer_name"] or "").casefold().strip()==normalized:
      match=row; break
   consent=0
   if match:
    new_name=name or match["customer_name"]
    new_phone=phone or match["phone"]
    new_need=body.need.strip() or match["need"]
    new_source=source if source not in ("import","manual","unknown") else match["source"]
    # Neither a staff member nor an importer can grant or withdraw customer consent.
    # Only the customer-facing one-time-token endpoint may change this state.
    consent=int(match["consent_to_follow_up"])
    c.execute("UPDATE ai_workflows SET customer_name=?,phone=?,need=?,source=?,consent_to_follow_up=?,next_action=?,updated_at=CURRENT_TIMESTAMP WHERE id=? AND tenant_id=?",
      (new_name,new_phone,new_need,new_source,consent,"ارزیابی سرنخ تکراری/به‌روزشده و تکمیل اطلاعات",match["id"],tid))
    wid=match["id"]; created=False
    audit(c,tid,"ai",None,"discovery.duplicate_updated","workflow",wid,{"source":source,"phone_match":bool(phone_digits),"operator_consent_field_ignored":body.consent_to_follow_up is not None})
   else:
    cur=c.execute("INSERT INTO ai_workflows(tenant_id,customer_name,phone,need,source,consent_to_follow_up,stage,next_action) VALUES(?,?,?,?,?,?,'lead',?)",
      (tid,name,phone,body.need.strip(),source,0,"ارزیابی خودکار سرنخ و شناسایی اطلاعات ناقص"))
    wid=cur.lastrowid; created=True
    audit(c,tid,"ai",None,"discovery.lead_ingested","workflow",wid,{"source":source,"has_phone":bool(phone_digits),"consent_to_follow_up":False,"operator_consent_field_ignored":body.consent_to_follow_up is not None})
  return {"id":wid,"created":created,"duplicate_detected":not created,"tenant_deduplication":True,"consent_to_follow_up":bool(consent),"next_action":"امتیازدهی، تکمیل داده‌های ناقص و پیگیری فقط پس از تأیید مستقیم مشتری"}
 @router.post("/api/ai/consent-requests/{workflow_id}")
 def create_consent_request(workflow_id:int,user=Depends(user_from_header)):
  """Create a one-time customer decision token; do not grant consent on behalf of the customer."""
  tid=user["tenant_id"]
  with db() as c:
   workflow=c.execute("SELECT id,status FROM ai_workflows WHERE id=? AND tenant_id=?",(workflow_id,tid)).fetchone()
   if not workflow: raise HTTPException(404,"فرایند یافت نشد.")
   if workflow["status"]!="active": raise HTTPException(409,"برای فرایند بسته‌شده درخواست رضایت جدید ساخته نمی‌شود.")
   # Revoke any older pending token so only the newest customer invitation can be used.
   c.execute("UPDATE ai_consent_requests SET status='revoked',decided_at=CURRENT_TIMESTAMP WHERE tenant_id=? AND workflow_id=? AND status='pending'",
    (tid,workflow_id))
   raw_token=secrets.token_urlsafe(32)
   token_hash=hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
   c.execute("INSERT INTO ai_consent_requests(tenant_id,workflow_id,token_hash,expires_at) VALUES(?,?,?,datetime(CURRENT_TIMESTAMP,'+7 days'))",
    (tid,workflow_id,token_hash))
   audit(c,tid,"human",user["id"],"consent.request_created","workflow",workflow_id,{"expires_in_days":7,"token_disclosed_once":True})
  return {"workflow_id":workflow_id,"consent_token":raw_token,"consent_url":"/ai/consent#"+raw_token,"expires_in_days":7,"send_automatically":False,"note":"پیوند را از کانال امن به خود مشتری بدهید؛ رضایت تا ثبت تصمیم مشتری فعال نمی‌شود."}

 @router.get("/ai/consent",response_class=HTMLResponse)
 def customer_consent_page():
  """Minimal public page; the token stays in the URL fragment and is posted in the request body."""
  return HTMLResponse("""<!doctype html><html lang="fa" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>تأیید رضایت پیگیری</title><style>body{font-family:Tahoma,Arial,sans-serif;background:#f2f5fb;color:#18243b;margin:0;padding:24px}.card{max-width:560px;margin:8vh auto;background:white;border:1px solid #dfe6f2;border-radius:16px;padding:24px;line-height:2}button{border:0;border-radius:9px;padding:12px 18px;margin:8px 4px;font:inherit;cursor:pointer;background:#2450a4;color:white}button.no{background:#e8edf7;color:#24334f}button:disabled{opacity:.5}.msg{margin-top:14px;padding:12px;background:#eef3ff;border-radius:9px;white-space:pre-wrap}</style><main class="card"><h2>درخواست رضایت برای پیگیری</h2><p>با انتخاب «موافقت»، اجازه می‌دهید شرکت از کانال انتخاب‌شده برای پیگیری درخواست شما با شما تماس بگیرد. این تصمیم قابل لغو است. هیچ پیام یا تماس خودکاری با این انتخاب ارسال نمی‌شود.</p><p>اگر این درخواست را انتظار نداشتید، هیچ گزینه‌ای را انتخاب نکنید و صفحه را ببندید.</p><button id="yes" onclick="decide(true)">موافقت با پیگیری</button><button id="no" class="no" onclick="decide(false)">عدم موافقت</button><div id="msg" class="msg">در حال بررسی پیوند…</div></main><script>const token=location.hash.slice(1);const msg=document.getElementById('msg');if(!token){msg.textContent='پیوند رضایت ناقص است؛ از فرستنده درخواست پیوند تازه کنید.';document.getElementById('yes').disabled=true;document.getElementById('no').disabled=true;}async function decide(consent){document.getElementById('yes').disabled=true;document.getElementById('no').disabled=true;try{const r=await fetch('/api/public/ai/consent',{method:'POST',headers:{'Content-Type':'application/json','Accept':'application/json'},body:JSON.stringify({token,consent})});const d=await r.json();if(!r.ok)throw Error(d.detail||'ثبت تصمیم انجام نشد');msg.textContent=consent?'تصمیم شما ثبت شد. با موافقت شما، امکان پیگیری در محدوده درخواست فراهم است.':'عدم موافقت شما ثبت شد؛ پیگیری بعدی مجاز نیست.';history.replaceState(null,'',location.pathname);}catch(e){msg.textContent=e.message;document.getElementById('yes').disabled=false;document.getElementById('no').disabled=false;}}</script></html>""")

 @router.post("/api/public/ai/consent")
 def decide_customer_consent(body:ConsentDecisionIn):
  """Record consent only when the customer presents the one-time token."""
  token_hash=hashlib.sha256(body.token.encode("utf-8")).hexdigest()
  with db() as c:
   request_row=c.execute("SELECT id,tenant_id,workflow_id,status,expires_at,expires_at<=CURRENT_TIMESTAMP AS expired FROM ai_consent_requests WHERE token_hash=?",(token_hash,)).fetchone()
   if not request_row: raise HTTPException(404,"درخواست رضایت معتبر نیست.")
   if request_row["status"]!="pending": raise HTTPException(409,"این درخواست رضایت قبلاً تعیین تکلیف شده یا با درخواست جدیدتری جایگزین شده است.")
   if request_row["expired"]:
    raise HTTPException(410,"مهلت درخواست رضایت پایان یافته است.")
   workflow=c.execute("SELECT status FROM ai_workflows WHERE id=? AND tenant_id=?",(request_row["workflow_id"],request_row["tenant_id"])).fetchone()
   if not workflow: raise HTTPException(404,"فرایند یافت نشد.")
   if body.consent and workflow["status"]!="active":
    raise HTTPException(409,"برای فرایند بسته‌شده رضایت پیگیری فعال نمی‌شود.")
   status="granted" if body.consent else "declined"
   updated=c.execute("UPDATE ai_consent_requests SET status=?,decided_at=CURRENT_TIMESTAMP WHERE id=? AND status='pending' AND expires_at>CURRENT_TIMESTAMP",
    (status,request_row["id"]))
   if updated.rowcount!=1: raise HTTPException(409,"درخواست رضایت هم‌زمان تعیین تکلیف شده یا منقضی است.")
   c.execute("UPDATE ai_workflows SET consent_to_follow_up=?,updated_at=CURRENT_TIMESTAMP WHERE id=? AND tenant_id=?",
    (int(body.consent),request_row["workflow_id"],request_row["tenant_id"]))
   audit(c,request_row["tenant_id"],"customer",None,"consent."+status,"workflow",request_row["workflow_id"],{"consent":bool(body.consent),"one_time_token":True})
  return {"workflow_id":request_row["workflow_id"],"consent_to_follow_up":bool(body.consent),"status":status,"token_reusable":False}

 @router.post("/api/ai/followups")
 def schedule_followup(body:FollowupIn,user=Depends(user_from_header)):
  tid=user["tenant_id"]
  with db() as c:
   w=c.execute("SELECT id,consent_to_follow_up,status FROM ai_workflows WHERE id=? AND tenant_id=?",(body.workflow_id,tid)).fetchone()
   if not w: raise HTTPException(404,"سرنخ یا فرایند یافت نشد.")
   if not w["consent_to_follow_up"]: raise HTTPException(409,"برای پیگیری بیرونی، رضایت صریح مشتری لازم است.")
   if w["status"]!="active": raise HTTPException(409,"برای فرایند بسته‌شده پیگیری جدید زمان‌بندی نمی‌شود.")
   cur=c.execute("INSERT INTO ai_followups(tenant_id,workflow_id,channel,status,due_at) VALUES(?,?,?,'queued',datetime(CURRENT_TIMESTAMP, '+' || ? || ' minutes'))",
     (tid,body.workflow_id,body.channel.strip(),body.due_in_minutes))
   fid=cur.lastrowid
   audit(c,tid,"ai",None,"followup.scheduled","followup",fid,{"workflow_id":body.workflow_id,"channel":body.channel,"due_in_minutes":body.due_in_minutes})
  return {"id":fid,"workflow_id":body.workflow_id,"status":"queued","due_in_minutes":body.due_in_minutes,"external_message_sent":False}
 @router.get("/api/ai/followups")
 def list_followups(user=Depends(user_from_header)):
  with db() as c:
   rows=c.execute("SELECT f.id,f.workflow_id,f.channel,f.status,f.due_at,f.draft,f.created_at FROM ai_followups f WHERE f.tenant_id=? ORDER BY f.due_at,f.id DESC LIMIT 200",(user["tenant_id"],)).fetchall()
  return [{"id":r["id"],"workflow_id":r["workflow_id"],"channel":r["channel"],"status":r["status"],"due_at":r["due_at"],"draft":r["draft"],"sent":False,"created_at":r["created_at"]} for r in rows]
 @router.post("/api/ai/followups/run")
 def run_due_followups(user=Depends(user_from_header)):
  tid=user["tenant_id"]; processed=[]
  with db() as c:
   rows=c.execute("SELECT f.*,w.customer_name,w.need,w.consent_to_follow_up,w.status AS workflow_status FROM ai_followups f JOIN ai_workflows w ON w.id=f.workflow_id AND w.tenant_id=f.tenant_id WHERE f.tenant_id=? AND f.status='queued' AND f.due_at<=CURRENT_TIMESTAMP ORDER BY f.due_at,f.id LIMIT 100",(tid,)).fetchall()
   for r in rows:
    if not r["consent_to_follow_up"] or r["workflow_status"]!="active":
     status="blocked"; draft=""
     reason="رضایت پیگیری موجود نیست یا فرایند بسته شده است"
    else:
     status="draft_ready"
     reason=""
     need=(r["need"] or "").strip()
     draft="سلام "+(r["customer_name"] or "وقت بخیر")+"، برای پیگیری درخواست شما"+(" درباره «"+need[:240]+"»" if need else "")+" آماده کمک هستیم. آیا مایلید اطلاعات یا مرحله بعد را بررسی کنیم؟"
    c.execute("UPDATE ai_followups SET status=?,draft=?,updated_at=CURRENT_TIMESTAMP WHERE id=? AND tenant_id=? AND status='queued'",(status,draft,r["id"],tid))
    audit(c,tid,"ai",None,"followup."+status,"followup",r["id"],{"workflow_id":r["workflow_id"],"reason":reason,"sent":False})
    processed.append({"id":r["id"],"status":status,"draft":draft,"sent":False,"reason":reason})
  return {"processed":len(processed),"results":processed,"external_message_sent":False,"note":"متن پیگیری آماده می‌شود؛ ارسال واقعی تا اتصال کانال و فعال‌سازی مجوز ارسال انجام نمی‌شود."}

 @router.get("/api/ai/evaluations/profile")
 def get_evaluation_profile(user=Depends(user_from_header)):
  with db() as c:
   row=c.execute(
    "SELECT weights_json,band_thresholds_json,version,updated_at,updated_by FROM ai_evaluation_profiles WHERE tenant_id=?",
    (user["tenant_id"],)
   ).fetchone()
  if not row:
   return {"configured":False,"version":0,"weights":DEFAULT_EVALUATION_WEIGHTS,
           "band_thresholds":DEFAULT_EVALUATION_BANDS,"defaults_are_proposed":True}
  return {"configured":True,"version":row["version"],"weights":json.loads(row["weights_json"]),
          "band_thresholds":json.loads(row["band_thresholds_json"]),
          "updated_at":row["updated_at"],"updated_by":row["updated_by"],
          "defaults_are_proposed":False}

 @router.put("/api/ai/evaluations/profile")
 def update_evaluation_profile(body:EvaluationProfileIn,user=Depends(user_from_header)):
  if set(body.weights) != set(EVALUATION_WEIGHT_KEYS):
   raise HTTPException(422,"وزن‌ها باید دقیقاً شامل هفت بُعد استاندارد ارزیابی مشتری باشند.")
  weights={key:float(body.weights[key]) for key in EVALUATION_WEIGHT_KEYS}
  if any(not math.isfinite(value) or value<0 or value>100 for value in weights.values()):
   raise HTTPException(422,"هر وزن باید عددی معتبر بین صفر تا صد باشد.")
  if abs(sum(weights.values())-100)>0.001:
   raise HTTPException(422,"مجموع وزن‌ها باید دقیقاً ۱۰۰ باشد.")
  bands=body.band_thresholds
  if any(value<0 or value>100 for value in bands) or bands != sorted(bands,reverse=True) or len(set(bands))!=4:
   raise HTTPException(422,"آستانه‌ها باید چهار عدد یکتا بین صفر تا صد و به ترتیب نزولی باشند.")
  with db() as c:
   require_approval_authority(c,user)
   current=c.execute("SELECT version FROM ai_evaluation_profiles WHERE tenant_id=?",(user["tenant_id"],)).fetchone()
   version=int(current["version"])+1 if current else 1
   c.execute("""INSERT INTO ai_evaluation_profiles
    (tenant_id,weights_json,band_thresholds_json,version,updated_by)
    VALUES(?,?,?,?,?)
    ON CONFLICT(tenant_id) DO UPDATE SET weights_json=excluded.weights_json,
    band_thresholds_json=excluded.band_thresholds_json,version=excluded.version,
    updated_by=excluded.updated_by,updated_at=CURRENT_TIMESTAMP""",
    (user["tenant_id"],json.dumps(weights,sort_keys=True),json.dumps(bands),version,user["id"]))
   audit(c,user["tenant_id"],"human",user["id"],"evaluation.profile.updated","evaluation_profile",None,
         {"version":version,"weights":weights,"band_thresholds":bands})
  return {"configured":True,"version":version,"weights":weights,"band_thresholds":bands,
          "defaults_are_proposed":False,"message":"تنظیمات ارزیابی فقط برای همین شرکت ذخیره شد؛ امتیاز نهایی بدون داده کافی تولید نمی‌شود."}

 @router.get("/api/ai/agents")
 def agents(user=Depends(user_from_header)):
  return {"product":"LEADORA","separate_from_ARIANA":True,"command_center":"AI Command Center","agents":ALL_AGENTS,"evaluation_agents":EVALUATION_AGENTS,"human_approval_gates":GATES,"external_side_effects_require_integrations":True}
 @router.post("/api/ai/agent-evaluations",status_code=201)
 def create_agent_evaluation(body:AgentEvaluationIn,user=Depends(user_from_header)):
  """Record an observed evaluation; this is audit data, not automatic model training."""
  known={agent["id"] for agent in ALL_AGENTS}
  if body.agent_id not in known:
   raise HTTPException(422,"شناسه عامل هوش مصنوعی ثبت نشده است.")
  tid=user["tenant_id"]
  with db() as c:
   if body.task_id is not None:
    task=c.execute("SELECT id,agent_id FROM ai_agent_tasks WHERE id=? AND tenant_id=?",(body.task_id,tid)).fetchone()
    if not task:
     raise HTTPException(404,"وظیفه پیدا نشد یا متعلق به این شرکت نیست.")
    if task["agent_id"]!=body.agent_id:
     raise HTTPException(422,"عامل ارزیابی با عامل وظیفه یکسان نیست.")
   cur=c.execute("""INSERT INTO ai_agent_evaluations
    (tenant_id,agent_id,task_id,metric,expected_value,observed_value,score,notes,created_by)
    VALUES(?,?,?,?,?,?,?,?,?)""",
    (tid,body.agent_id,body.task_id,body.metric.strip(),body.expected_value.strip(),
     body.observed_value.strip(),body.score,body.notes.strip(),user["id"]))
   row=c.execute("SELECT id,agent_id,task_id,metric,expected_value,observed_value,score,notes,created_at FROM ai_agent_evaluations WHERE id=? AND tenant_id=?",(cur.lastrowid,tid)).fetchone()
   audit(c,tid,"human",user["id"],"agent.evaluation.recorded","agent_evaluation",cur.lastrowid,{"agent_id":body.agent_id,"metric":body.metric,"score":body.score,"model_training":False})
  return {**dict(row),"training_data":False,"message":"ارزیابی ثبت شد؛ این رکورد به‌تنهایی مدل را آموزش یا تغییر نمی‌دهد."}

 @router.get("/api/ai/agent-evaluations")
 def list_agent_evaluations(agent_id:Optional[str]=None,user=Depends(user_from_header)):
  tid=user["tenant_id"]
  with db() as c:
   rows=c.execute("SELECT id,agent_id,task_id,metric,expected_value,observed_value,score,notes,created_at FROM ai_agent_evaluations WHERE tenant_id=?"+(" AND agent_id=?" if agent_id else "")+" ORDER BY id DESC LIMIT 200",(tid,agent_id) if agent_id else (tid,)).fetchall()
  return {"scope":"tenant","items":[{**dict(row),"training_data":False} for row in rows]}

 @router.get("/api/ai/command-center")
 def dashboard(user=Depends(user_from_header)):
  tid=user["tenant_id"]
  with db() as c:
   total=c.execute("SELECT COUNT(*) n FROM ai_workflows WHERE tenant_id=?",(tid,)).fetchone()["n"]
   active=c.execute("SELECT COUNT(*) n FROM ai_workflows WHERE tenant_id=? AND status='active'",(tid,)).fetchone()["n"]
   pending=c.execute("SELECT COUNT(*) n FROM ai_approvals WHERE tenant_id=? AND status='pending'",(tid,)).fetchone()["n"]
   conv=c.execute("SELECT COUNT(*) n FROM ai_conversations WHERE tenant_id=? AND status='open'",(tid,)).fetchone()["n"]
   task_count=c.execute("SELECT COUNT(*) n FROM ai_agent_tasks WHERE tenant_id=? AND status IN ('queued','blocked','needs_human')",(tid,)).fetchone()["n"]
   stages=[dict(r) for r in c.execute("SELECT stage,COUNT(*) count FROM ai_workflows WHERE tenant_id=? AND status='active' GROUP BY stage",(tid,)).fetchall()]
   recent=[dict(r) for r in c.execute("SELECT id,customer_name,stage,status,human_required,next_action,updated_at FROM ai_workflows WHERE tenant_id=? ORDER BY id DESC LIMIT 10",(tid,)).fetchall()]
  return {"summary":{"workflows_total":total,"workflows_active":active,"approvals_pending":pending,"open_conversations":conv,"agent_tasks_pending":task_count},"stages":[{**r,"label":LABELS.get(r["stage"],r["stage"])} for r in stages],"recent_workflows":recent,"automation_policy":{"routine_actions":"only after verified data, permissions and policy checks","human_approval_gates":GATES,"live_llm_configured":active_ai_provider()["configured"],"ai_provider":active_ai_provider(),"external_channels_connected":False,"payment_execution_connected":False}}
 @router.post("/api/ai/workflows")
 def create_workflow(body:WorkflowIn,user=Depends(user_from_header)):
  tid=user["tenant_id"]
  with db() as c:
   cur=c.execute("INSERT INTO ai_workflows(tenant_id,customer_name,phone,need,source,consent_to_follow_up,stage,next_action) VALUES(?,?,?,?,?,?,'lead',?)",(tid,body.customer_name.strip(),body.phone.strip(),body.need.strip(),body.source.strip(),0,"ارزیابی اولیه سرنخ و تکمیل اطلاعات ضروری"))
   wid=cur.lastrowid
   audit(c,tid,"human",user["id"],"workflow.created","workflow",wid,{"stage":"lead"})
  return {"id":wid,"stage":"lead","stage_label":LABELS["lead"],"status":"active","next_action":"ارزیابی اولیه سرنخ و تکمیل اطلاعات ضروری"}
 @router.get("/api/ai/workflows")
 def workflows(stage:Optional[str]=None,user=Depends(user_from_header)):
  if stage and stage not in STAGES: raise HTTPException(422,"مرحله فرایند نامعتبر است.")
  with db() as c:
   rows=c.execute("SELECT * FROM ai_workflows WHERE tenant_id=?"+(" AND stage=?" if stage else "")+" ORDER BY id DESC LIMIT 200", (user["tenant_id"],stage) if stage else (user["tenant_id"],)).fetchall()
  return [{"id":r["id"],"customer_name":r["customer_name"],"phone":r["phone"],"need":r["need"],"source":r["source"],"stage":r["stage"],"stage_label":LABELS.get(r["stage"],r["stage"]),"status":r["status"],"consent_to_follow_up":bool(r["consent_to_follow_up"]),"human_required":bool(r["human_required"]),"next_action":r["next_action"],"created_at":r["created_at"],"updated_at":r["updated_at"]} for r in rows]
 @router.post("/api/ai/workflows/{workflow_id}/advance")
 def advance(workflow_id:int,body:AdvanceIn,user=Depends(user_from_header)):
  mapping={"qualify":("qualified","تکمیل امتیازدهی"),"draft_contact":("contact_drafted","بازبینی پیام و ارسال در کانال مجاز"),"discover_need":("need_discovered","تکمیل نیاز و شرایط"),"draft_offer":("offer_drafted","بازبینی پیشنهاد و قیمت معتبر"),"request_order_confirmation":("order_pending_confirmation","دریافت تأیید صریح مشتری"),"confirm_order":("order_confirmed","کنترل موجودی و آماده‌سازی انبار"),"start_picking":("picking","برداشت و کنترل اقلام"),"mark_ready_to_ship":("ready_to_ship","تأیید برنامه ارسال"),"start_delivery":("in_delivery","ثبت پیگیری از سامانه حمل"),"mark_delivered":("delivered","تطبیق مدرک تحویل"),"request_settlement":("settlement_pending","تطبیق فاکتور و رسید"),"mark_settled":("settled","کنترل نهایی"),"close":("closed","ثبت علت بستن")}
  if body.action not in mapping: raise HTTPException(422,"اقدام نامعتبر است.")
  tid=user["tenant_id"]; stage,next_action=mapping[body.action]
  human=body.action in ("draft_contact","draft_offer","confirm_order","start_delivery","mark_settled")
  allowed_from={"qualify":["lead"],"draft_contact":["qualified"],"discover_need":["contact_drafted","qualified"],"draft_offer":["need_discovered"],"request_order_confirmation":["offer_drafted"],"confirm_order":["order_pending_confirmation"],"start_picking":["order_confirmed"],"mark_ready_to_ship":["picking"],"start_delivery":["ready_to_ship"],"mark_delivered":["in_delivery"],"request_settlement":["delivered"],"mark_settled":["settlement_pending"]}
  with db() as c:
   row=c.execute("SELECT id,stage,consent_to_follow_up FROM ai_workflows WHERE id=? AND tenant_id=?",(workflow_id,tid)).fetchone()
   if not row: raise HTTPException(404,"فرایند یافت نشد.")
   if body.action in allowed_from and row["stage"] not in allowed_from[body.action]:
    raise HTTPException(409,"ترتیب فرایند رعایت نشده است؛ مرحله فعلی: "+LABELS.get(row["stage"],row["stage"]))
   if body.action=="draft_contact" and not row["consent_to_follow_up"]:
    raise HTTPException(409,"پیش‌نویس تماس تا ثبت رضایت مشتری مجاز نیست.")
   # These transitions represent external facts, not an owner's permission.
   # Never let an internal approval impersonate customer consent, carrier dispatch,
   # or verified payment evidence. Those integrations are not connected yet.
   blocked_external_facts={
    "confirm_order":"تأیید سفارش باید از خود مشتری و از مسیر ثبت‌شده دریافت شود؛ تأیید مالک جایگزین رضایت مشتری نیست.",
    "start_delivery":"شروع ارسال فقط پس از اتصال شرکت حمل و دریافت شناسه معتبر اعزام قابل ثبت است.",
    "mark_delivered":"تحویل فقط پس از دریافت و تطبیق مدرک تحویل معتبر از شرکت حمل یا تأیید مستند مشتری قابل ثبت است.",
    "mark_settled":"تسویه فقط پس از تطبیق رسید معتبر یا پاسخ تأییدشده درگاه/بانک قابل ثبت است."
   }
   if body.action in blocked_external_facts:
    raise HTTPException(409,blocked_external_facts[body.action])
   human_required=human
   c.execute("UPDATE ai_workflows SET stage=?,human_required=?,next_action=?,updated_at=CURRENT_TIMESTAMP WHERE id=? AND tenant_id=?",(stage,int(human_required),next_action,workflow_id,tid))
   if human:
    c.execute("INSERT INTO ai_approvals(tenant_id,workflow_id,action,status,requested_by,note) VALUES(?,?,?,'pending','ai',?)",(tid,workflow_id,body.action,body.note))
   # Client-supplied approval flags are untrusted; only the authenticated approval endpoint may attribute a human actor.
   audit(c,tid,"ai",None,"workflow.advanced","workflow",workflow_id,{"action":body.action,"stage":stage,"client_claimed_approval":body.approved})
  return {"id":workflow_id,"stage":stage,"stage_label":LABELS[stage],"human_required":human_required,"next_action":next_action,"external_action_executed":False}
 @router.get("/api/ai/approvals")
 def approvals(user=Depends(user_from_header)):
  with db() as c: rows=c.execute("SELECT id,workflow_id,action,status,note,created_at FROM ai_approvals WHERE tenant_id=? ORDER BY id DESC LIMIT 200",(user["tenant_id"],)).fetchall()
  return [dict(r) for r in rows]
 @router.post("/api/ai/approvals/{approval_id}/decide")
 def decide(approval_id:int,body:AdvanceIn,user=Depends(user_from_header)):
  with db() as c:
   require_approval_authority(c,user)
   row=c.execute("SELECT * FROM ai_approvals WHERE id=? AND tenant_id=?",(approval_id,user["tenant_id"])).fetchone()
   if not row: raise HTTPException(404,"درخواست تأیید یافت نشد.")
   if row["status"]!="pending": raise HTTPException(409,"درخواست قبلاً تعیین تکلیف شده است.")
   status="approved" if body.approved else "rejected"
   c.execute("UPDATE ai_approvals SET status=?,decided_by=?,note=?,decided_at=CURRENT_TIMESTAMP WHERE id=? AND tenant_id=?",(status,user["id"],body.note,approval_id,user["tenant_id"]))
   if row["workflow_id"]: c.execute("UPDATE ai_workflows SET human_required=0,updated_at=CURRENT_TIMESTAMP WHERE id=? AND tenant_id=?",(row["workflow_id"],user["tenant_id"]))
   audit(c,user["tenant_id"],"human",user["id"],"approval."+status,"approval",approval_id,{"action":row["action"],"note":body.note})
  return {"id":approval_id,"status":status,"external_action_executed":False}
 @router.post("/api/ai/chat")
 def chat(body:ChatIn,user=Depends(user_from_header)):
  tid=user["tenant_id"]; msg=body.message.strip()
  if not msg: raise HTTPException(422,"پیام خالی است.")
  intent=classify(msg); handoff=intent in ("complaint","human_handoff")
  with db() as c:
   cid=body.conversation_id
   if cid is None:
    cur=c.execute("INSERT INTO ai_conversations(tenant_id,customer_name,phone,channel,consent_to_follow_up) VALUES(?,?,?,?,?)",(tid,body.customer_name.strip(),body.phone.strip(),body.channel.strip(),0)); cid=cur.lastrowid
   else:
    exists=c.execute("SELECT id FROM ai_conversations WHERE id=? AND tenant_id=?",(cid,tid)).fetchone()
    if not exists: raise HTTPException(404,"گفت‌وگو یافت نشد.")
    # A tenant operator cannot grant customer consent by setting a request-body flag.
   prior=[{"role":r["role"],"content":r["content"]} for r in c.execute("SELECT role,content FROM ai_messages WHERE tenant_id=? AND conversation_id=? ORDER BY id DESC LIMIT 8",(tid,cid)).fetchall()][::-1]
   c.execute("INSERT INTO ai_messages(tenant_id,conversation_id,role,content,intent,agent_id) VALUES(?,?, 'customer', ?, ?, 'sales_chat')",(tid,cid,msg,intent))
   answer=call_live_llm(msg,intent,body.customer_name,prior)
   llm_used=bool(answer)
   if not answer: answer=reply(msg,intent,body.customer_name)
   c.execute("INSERT INTO ai_messages(tenant_id,conversation_id,role,content,intent,agent_id) VALUES(?,?, 'assistant', ?, ?, 'sales_chat')",(tid,cid,answer,intent))
   audit(c,tid,"ai",None,"chat.responded","conversation",cid,{"intent":intent,"channel":body.channel})
   consent_row=c.execute("SELECT consent_to_follow_up FROM ai_conversations WHERE id=? AND tenant_id=?",(cid,tid)).fetchone()
   if handoff: c.execute("INSERT INTO ai_approvals(tenant_id,action,status,requested_by,note) VALUES(?,?,'pending','ai',?)",(tid,"human_handoff",f"گفت‌وگوی {cid}: ارجاع انسانی، قصد={intent}"))
  return {"conversation_id":cid,"intent":intent,"agent":"sales_chat","reply":answer,"handoff_required":handoff,"automation":{"live_llm":llm_used,"external_message_sent":False,"consent_to_follow_up":bool(consent_row["consent_to_follow_up"])}}
 @router.get("/api/ai/chat/{conversation_id}")
 def history(conversation_id:int,user=Depends(user_from_header)):
  with db() as c:
   conv=c.execute("SELECT id,customer_name,phone,channel,consent_to_follow_up,status,created_at FROM ai_conversations WHERE id=? AND tenant_id=?",(conversation_id,user["tenant_id"])).fetchone()
   if not conv: raise HTTPException(404,"گفت‌وگو یافت نشد.")
   messages=[dict(r) for r in c.execute("SELECT id,role,content,intent,agent_id,created_at FROM ai_messages WHERE conversation_id=? AND tenant_id=? ORDER BY id",(conversation_id,user["tenant_id"])).fetchall()]
  return {"conversation":dict(conv),"messages":messages}
 @router.get("/api/ai/tasks")
 def tasks(status:Optional[str]=None,user=Depends(user_from_header)):
  allowed=("queued","completed","blocked","needs_human","failed")
  if status and status not in allowed: raise HTTPException(422,"وضعیت وظیفه نامعتبر است.")
  with db() as c:
   rows=c.execute("SELECT * FROM ai_agent_tasks WHERE tenant_id=?"+(" AND status=?" if status else "")+" ORDER BY priority ASC,id DESC LIMIT 200",(user["tenant_id"],status) if status else (user["tenant_id"],)).fetchall()
  return [{"id":r["id"],"workflow_id":r["workflow_id"],"agent_id":r["agent_id"],"task_type":r["task_type"],"status":r["status"],"priority":r["priority"],"input":json.loads(r["input_json"] or "{}"),"output":json.loads(r["output_json"] or "{}"),"created_at":r["created_at"],"updated_at":r["updated_at"]} for r in rows]
 @router.post("/api/ai/orchestrate")
 def orchestrate(user=Depends(user_from_header)):
  tid=user["tenant_id"]
  plan={"lead":("qualification","qualify",10),"qualified":("outreach","draft_contact",20),"contact_drafted":("sales_chat","discover_need",20),"need_discovered":("offer","draft_offer",25),"offer_drafted":("order_guard","request_order_confirmation",20),"order_pending_confirmation":("order_guard","await_customer_confirmation",15),"order_confirmed":("warehouse","prepare_picklist",20),"picking":("warehouse","human_pick_pack",10),"ready_to_ship":("delivery","dispatch_order",20),"in_delivery":("delivery","verify_delivery",20),"delivered":("settlement","reconcile_payment",20),"settlement_pending":("settlement","reconcile_payment",15),"settled":("retention","retention_followup",40)}
  created=[]; ran=[]
  with db() as c:
   rows=c.execute("SELECT * FROM ai_workflows WHERE tenant_id=? AND status='active' ORDER BY id",(tid,)).fetchall()
   for w in rows:
    spec=plan.get(w["stage"])
    if not spec: continue
    agent,task_type,priority=spec
    exists=c.execute("SELECT id FROM ai_agent_tasks WHERE tenant_id=? AND workflow_id=? AND task_type=? AND status!='failed'",(tid,w["id"],task_type)).fetchone()
    if exists: continue
    cur=c.execute("INSERT INTO ai_agent_tasks(tenant_id,workflow_id,agent_id,task_type,priority,input_json) VALUES(?,?,?,?,?,?)",(tid,w["id"],agent,task_type,priority,json.dumps({"stage":w["stage"],"customer_name":w["customer_name"],"need":w["need"],"consent_to_follow_up":bool(w["consent_to_follow_up"])},ensure_ascii=False)))
    created.append(cur.lastrowid)
   audit(c,tid,"ai",None,"orchestrator.dispatched","tenant",tid,{"created_tasks":len(created),"active_workflows":len(rows)})
  for task_id in created:
   result=execute_task(task_id,tid)
   ran.append({"task_id":task_id,**result})
  return {"created_tasks":len(created),"processed":len(ran),"results":ran,"note":"وظایف امن به‌صورت محدود اجرا شدند؛ ارسال بیرونی، پرداخت، اعزام و عملیات فیزیکی بدون اتصال و تأیید اجرا نمی‌شوند."}
 def execute_task(task_id,tid):
  with db() as c:
   t=c.execute("SELECT * FROM ai_agent_tasks WHERE id=? AND tenant_id=?",(task_id,tid)).fetchone()
   if not t: raise HTTPException(404,"وظیفه پیدا نشد.")
   if t["status"]!="queued": return {"status":t["status"],"message":"این وظیفه در صف اجرا نیست."}
   w=c.execute("SELECT * FROM ai_workflows WHERE id=? AND tenant_id=?",(t["workflow_id"],tid)).fetchone()
   if not w: raise HTTPException(404,"فرایند مرتبط پیدا نشد.")
   kind=t["task_type"]; status="completed"; output={}; new_stage=None; next_action=w["next_action"]
   if kind=="qualify":
    # Explainable first-pass score; never infer buying intent from missing data.
    factors=[]
    score=0
    if w["customer_name"].strip():
     score+=10; factors.append({"factor":"نام مشتری","points":10,"reason":"نام ثبت شده"})
    else:
     factors.append({"factor":"نام مشتری","points":0,"reason":"نام تکمیل نشده"})
    if w["need"].strip():
     score+=35; factors.append({"factor":"نیاز مشخص","points":35,"reason":"نیاز در پرونده ثبت شده"})
    else:
     factors.append({"factor":"نیاز مشخص","points":0,"reason":"نیاز باید با پرسش هدفمند کشف شود"})
    if w["phone"].strip():
     score+=15; factors.append({"factor":"راه تماس","points":15,"reason":"شماره تماس ثبت شده"})
    else:
     factors.append({"factor":"راه تماس","points":0,"reason":"راه تماس ثبت نشده"})
    if w["source"].strip() and w["source"].strip().lower() not in ("manual","unknown","نامشخص"):
     score+=10; factors.append({"factor":"منبع سرنخ","points":10,"reason":"منبع سرنخ مشخص است"})
    else:
     factors.append({"factor":"منبع سرنخ","points":0,"reason":"منبع سرنخ نیازمند ثبت است"})
    if w["consent_to_follow_up"]:
     score+=20; factors.append({"factor":"رضایت پیگیری","points":20,"reason":"رضایت ثبت شده"})
    else:
     factors.append({"factor":"رضایت پیگیری","points":0,"reason":"ارتباط تبلیغاتی/پیگیری بیرونی مجاز نیست"})
    if w["need"].strip() and len(w["need"].strip())>=25:
     score+=10; factors.append({"factor":"جزئیات نیاز","points":10,"reason":"شرح نیاز جزئیات کافی دارد"})
    else:
     factors.append({"factor":"جزئیات نیاز","points":0,"reason":"مقدار، زمان یا شرایط خرید را روشن کنید"})
    tier="hot" if score>=75 else ("warm" if score>=45 else "needs_enrichment")
    missing=[f["factor"] for f in factors if f["points"]==0]
    questions=[]
    if not w["need"].strip(): questions.append("دقیقاً چه کالا یا خدمتی و برای چه کاربردی نیاز دارید؟")
    if w["need"].strip() and len(w["need"].strip())<25: questions.append("چه مقدار، چه زمان تحویل و چه مشخصاتی مدنظر است؟")
    if not w["phone"].strip(): questions.append("در صورت تمایل، راه تماس مناسب برای پیگیری چیست؟")
    if not w["consent_to_follow_up"]: questions.append("آیا رضایت می‌دهید از طریق کانال انتخابی خود پیگیری بعدی انجام شود؟")
    output={"lead_score":score,"tier":tier,"score_method":"explainable_rules_v1","factors":factors,"missing_fields":missing,"targeted_questions":questions,"reason":"امتیاز بر اساس داده‌های ثبت‌شده محاسبه شده؛ این امتیاز تضمین خرید نیست."}
    new_stage="qualified"; next_action=("تکمیل داده‌های ناقص سرنخ: "+ "؛ ".join(questions[:2])) if questions else "تهیه پیش‌نویس ارتباط متناسب با نیاز و کانال مجاز"
   elif kind=="draft_contact":
    if not w["consent_to_follow_up"]:
     status="blocked"; output={"reason":"رضایت پیگیری ثبت نشده است"}
    else:
     output={"draft":"سلام، برای بررسی دقیق نیاز شما آماده‌ایم. لطفاً کالا/خدمت، مقدار و زمان تحویل موردنظر را تأیید کنید.","sent":False}
     new_stage="contact_drafted"; next_action="تکمیل نیاز مشتری از طریق کانال مجاز"
   elif kind=="discover_need":
    if not w["need"].strip():
     status="blocked"; output={"reason":"نیاز مشتری هنوز ثبت نشده است"}
    else:
     output={"need_summary":w["need"],"source":"workflow_record"}; new_stage="need_discovered"; next_action="اتصال کاتالوگ و قیمت معتبر برای تهیه پیشنهاد"
   elif kind=="draft_offer":
    status="blocked"; output={"reason":"کاتالوگ، قیمت‌نامه و موجودی معتبر به موتور پیشنهاد متصل نیستند؛ قیمت‌سازی ممنوع است"}
   elif kind in ("request_order_confirmation","await_customer_confirmation"):
    status="blocked"; output={"reason":"منتظر تعامل واقعی مشتری و ثبت تأیید صریح سفارش هستیم","sent":False}
   elif kind in ("prepare_picklist","human_pick_pack"):
    status="needs_human"; output={"reason":"برداشت، شمارش و بسته‌بندی فیزیکی باید توسط نیروی انبار انجام و ثبت شود"}
   elif kind in ("dispatch_order","verify_delivery"):
    status="blocked"; output={"reason":"اتصال شرکت حمل و مدرک تحویل هنوز پیکربندی نشده است"}
   elif kind=="reconcile_payment":
    status="blocked"; output={"reason":"برای تطبیق تسویه، فاکتور معتبر و رسید پرداخت یا اتصال درگاه/بانک لازم است"}
   elif kind=="retention_followup":
    if not w["consent_to_follow_up"]:
     status="blocked"; output={"reason":"رضایت برای پیگیری بعدی ثبت نشده است"}
    else:
     output={"draft":"سلام، امیدواریم تجربه خوبی داشته باشید. آیا برای سفارش بعدی یا رفع نیاز جدید کمکی لازم دارید؟","sent":False}
   c.execute("UPDATE ai_agent_tasks SET status=?,output_json=?,updated_at=CURRENT_TIMESTAMP WHERE id=? AND tenant_id=?",(status,json.dumps(output,ensure_ascii=False),task_id,tid))
   if new_stage:
    c.execute("UPDATE ai_workflows SET stage=?,next_action=?,updated_at=CURRENT_TIMESTAMP WHERE id=? AND tenant_id=?",(new_stage,next_action,w["id"],tid))
   audit(c,tid,"ai",None,"agent.task."+status,"task",task_id,{"agent":t["agent_id"],"task_type":kind,"workflow_id":w["id"],"output":output})
  return {"status":status,"task_type":kind,"output":output}
 @router.post("/api/ai/tasks/{task_id}/run")
 def run_task(task_id:int,user=Depends(user_from_header)):
  return execute_task(task_id,user["tenant_id"])

 @router.get("/api/ai/health")
 def health(user=Depends(user_from_header)):
  with db() as c: c.execute("SELECT 1").fetchone()
  return {"status":"ok","tenant_isolated":True,"persistence":"sqlite","registered_agents":len(AGENTS),"live_llm_configured":active_ai_provider()["configured"],"ai_provider":active_ai_provider(),"external_channels_connected":False,"payment_execution_connected":False}
 @router.get("/api/ai/observability")
 def observability(user=Depends(user_from_header)):
  """Tenant-scoped operational snapshot; reports recorded state, not external system truth."""
  tid=user["tenant_id"]
  with db() as c:
   def count(sql,params=(tid,)):
    return int(c.execute(sql,params).fetchone()[0])
   workflows={
    "total":count("SELECT COUNT(*) FROM ai_workflows WHERE tenant_id=?"),
    "active":count("SELECT COUNT(*) FROM ai_workflows WHERE tenant_id=? AND status='active'"),
    "stale_over_72h":count("SELECT COUNT(*) FROM ai_workflows WHERE tenant_id=? AND status='active' AND updated_at < datetime('now','-72 hours')")
   }
   tasks={status:count("SELECT COUNT(*) FROM ai_agent_tasks WHERE tenant_id=? AND status=?",(tid,status)) for status in ("queued","blocked","needs_human","failed","completed")}
   approvals={status:count("SELECT COUNT(*) FROM ai_approvals WHERE tenant_id=? AND status=?",(tid,status)) for status in ("pending","approved","rejected")}
   followups={status:count("SELECT COUNT(*) FROM ai_followups WHERE tenant_id=? AND status=?",(tid,status)) for status in ("queued","draft_ready","cancelled","failed")}
   events=c.execute("SELECT id,actor_type,event_type,entity_type,entity_id,created_at FROM ai_audit_events WHERE tenant_id=? ORDER BY id DESC LIMIT 20",(tid,)).fetchall()
  return {
   "scope":"tenant",
   "generated_at_sql":"CURRENT_TIMESTAMP",
   "workflows":workflows,
   "agent_tasks":tasks,
   "approvals":approvals,
   "followups":followups,
   "recent_events":[dict(r) for r in events],
   "integrations":{"llm":active_ai_provider(),"messaging":"not_connected","catalog_inventory":"not_verified_as_connected","shipping":"not_connected","accounting_payment":"not_connected"},
   "safety_note":"شمارنده‌ها از پایگاه داده LEADORA هستند؛ تا زمان اتصال و آزمون سامانه‌های بیرونی، وضعیت زنده انبار، حمل، حسابداری یا پرداخت را اثبات نمی‌کنند."
  }

 return router
