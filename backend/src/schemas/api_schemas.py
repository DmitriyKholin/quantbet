from pydantic import BaseModel, EmailStr
from typing import Optional, List, Dict, Literal
from datetime import datetime


class Token(BaseModel):
    access_token: str
    token_type: str
    expires_in: Optional[int] = None
class UserResponse(BaseModel):
    id: int
    email: str
    role: str
    is_active: bool
    class Config:
        from_attributes = True
class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
class ForgotPasswordRequest(BaseModel):
    email: EmailStr
class GenericMessageResponse(BaseModel):
    status: str
    message: str
class SubscriptionResponse(BaseModel):
    plan_name: str
    status: str
    active_until: Optional[datetime]
    is_active: bool
    role: str
    can_use_pro_features: bool
    days_left: Optional[int]
class DashboardSummaryResponse(BaseModel):
    plan_name: str
    active_until: Optional[datetime]
    system_total_signals: int
    settled_count: int
    system_total_pnl: float
    avg_clv: float
    subscription_status: str
    days_left: Optional[int]
    pro_price_rub: int
class ValueBetResponse(BaseModel):
    match_id: int
    match_name: str
    league_name: Optional[str] = None
    match_date: Optional[datetime] = None
    bet_type: str
    available_odd: float
    raw_model_prob: float
    market_prob: float
    final_prob: float
    edge: float
    shrinkage_weight: float
    base_kelly_stake: Optional[float] = None
class AnalyzeBetRequest(BaseModel):
    match_id: int
    bet_type: str
    bankroll: float = 100000.0
class BetAnalysisResponse(BaseModel):
    status: str
    already_settled: bool
    bet_id: Optional[int]
    stake_amount: float
    placed_at: Optional[str]
    llm_uncertainty: float
    llm_reason: str
    injuries_risk: Optional[str] = None
    confidence_score: Optional[float] = None
    lineup_confirmed: Optional[bool] = None
    news_freshness_hours: Optional[int] = None
    source_count: Optional[int] = None
    detailed_reason: Optional[str] = None
    decision: dict
class BetHistoryResponse(BaseModel):
    bet_id: int
    match_id: int
    match_name: str
    league_name: Optional[str] = None
    bet_type: str
    placed_at: str
    status: str
    pnl: Optional[float]
    stake_amount: float
class CLVResponse(BaseModel):
    date: str
    match: str
    bet: str
    taken: float
    closing: float
    clv_pct: float
    status: str
class CLVSummaryResponse(BaseModel):
    avg_clv: float
    positive_clv_share: float
    total_samples: int
class CheckoutRequest(BaseModel):
    plan_name: str = "pro"
class CheckoutResponse(BaseModel):
    checkout_url: str
    payment_id: str
    plan_name: str
    status: str
class WebhookResponse(BaseModel):
    status: str
    message: Optional[str] = None
class PaymentStatusRefreshResponse(BaseModel):
    status: str
    message: str
    payment_status: Optional[str] = None
    subscription_status: str
    is_processing: bool
class BacktestHistoryRecord(BaseModel):
    date: str
    bet: str
    odd: float
    prob: float
    edge: float
    stake: float
    profit: float
    bank: float
    win: bool
    confidence_score: Optional[float] = None
    uncertainty_score: Optional[float] = None
    clv_pct: Optional[float] = None
class ChartPoint(BaseModel):
    date: str
    value: float
class PerformanceResponse(BaseModel):
    roi: float
    total_profit: float
    history: List[BacktestHistoryRecord]
    win_rate: float
    total_bets: int
    avg_stake: float
    equity_curve: List[ChartPoint]
    drawdown_curve: List[ChartPoint]
class PaymentHistoryResponse(BaseModel):
    payment_id: str
    plan_name: str
    amount: float
    status: str
    created_at: datetime
class ContactRequestCreate(BaseModel):
    name: str
    email: EmailStr
    message: str
class ContactRequestResponse(BaseModel):
    status: str
    message: str
class TopScoreOutcome(BaseModel):
    score: str
    prob: float
class OutcomeEdgeItem(BaseModel):
    outcome: str
    model_prob: float
    market_prob: float
    divergence_pct: float
    edge_pct: Optional[float] = None
class UpcomingMatchAnalyticsItem(BaseModel):
    match_id: int
    match_name: str
    league_name: Optional[str] = None
    match_date: datetime
    prob_1: float
    prob_x: float
    prob_2: float
    home_xg: float
    away_xg: float
    btts_yes: float
    over_25: float
    bk_odds: Optional[dict] = None
    h_str: float
    a_str: float
    top_scores: Optional[List[TopScoreOutcome]] = None
    blend_weights: Optional[Dict[str, float]] = None
    source_note: Optional[str] = None
    market_vs_model_divergence: Optional[Dict[str, float]] = None
    edge_by_outcome: Optional[List[OutcomeEdgeItem]] = None
class UpcomingAnalyticsResponse(BaseModel):
    matches: List[UpcomingMatchAnalyticsItem]
class AiSummaryResponse(BaseModel):
    uncertainty_score: float
    injuries_risk: str
    detailed_reason: str
    source_count: int
    confidence_score: float
    lineup_confirmed: bool
    news_freshness_hours: int
    cache_status: Optional[str] = None
class AdminUserResponse(BaseModel):
    id: int
    email: str
    role: str
    is_active: bool
    auth_provider: str
    created_at: datetime
class AdminSubscriptionResponse(BaseModel):
    id: int
    user_id: int
    user_email: str
    plan_name: str
    active_until: Optional[datetime]
class AdminPaymentResponse(BaseModel):
    id: int
    user_id: int
    user_email: str
    external_payment_id: str
    plan_name: str
    amount: float
    status: str
    created_at: datetime
class AdminContactRequestResponse(BaseModel):
    id: int
    name: str
    email: str
    message: str
    status: str
    created_at: datetime
class AdminSignalsSummaryResponse(BaseModel):
    total_signals: int
    placed_signals: int
    settled_signals: int
    skipped_signals: int
    total_pnl: float
class AdminGrantProRequest(BaseModel):
    days: int = 30
class AdminUpdateContactStatusRequest(BaseModel):
    status: Literal["new", "in_progress", "done"]
class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str
class UpdateProfileRequest(BaseModel):
    full_name: str
class AccountProfileResponse(BaseModel):
    email: str
    full_name: Optional[str]
    auth_provider: str
    has_password: bool
