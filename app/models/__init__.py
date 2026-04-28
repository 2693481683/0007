from .user import User
from .department import Department
from .vehicle import Vehicle, PurchaseRequest, GPSRecord
from .budget import Budget, BudgetTransaction, BudgetAdjustment
from .maintenance import Maintenance, MaintenancePlan, MaintenanceItem
from .schedule import Schedule, InventoryRecord, InventoryDetail
from .repair import Repair, RepairPart
from .scrap import Scrap, ScrapApproval
from .notification import Notification, NotificationTemplate

from .workflow import (
    WorkflowDefinition, WorkflowNode, WorkflowEdge, WorkflowInstance,
    WorkflowTask, WorkflowHistory, WorkflowRule,
    GreenChannelConfig, RPATaskDefinition, RPAExecution
)

from .rules import (
    ApprovalRule, ApprovalMatrix, RiskAssessmentRule, RiskAssessment,
    ApprovalDelegation, TemporaryPermission
)

from .budget_enhanced import (
    BudgetDimension, BudgetDimensionValue, MultiDimBudget, BudgetAdjustmentDetail,
    FlexBudgetPool, PoolAllocation, BudgetAlert, BudgetDashboardSnapshot,
    SupplierOption, CostAlternative
)

from .notification_enhanced import (
    SmartNotificationRule, NotificationSchedule, RoleBasedNotificationConfig,
    UserNotificationPreference, PredictiveNotificationModel, PredictiveNotification,
    NotificationBatch, NotificationBatchItem, NotificationDeliveryLog
)

from .analytics import (
    ProcessAnalytics, NodePerformance, ApproverPerformance,
    AIAssistedApproval, ApprovalPattern, ProcessOptimizationLog
)
