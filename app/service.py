"""HarborFlow HF-V1 core domain service, CSV/JSONL loaders, and in-memory store."""
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import re

# Constants
RULE_VERSION = 'HF-V1'
VALID_PRIORITIES = {'standard', 'express'}
VALID_STATUSES = {'PICKED_UP', 'IN_TRANSIT', 'DELAYED', 'DELIVERED', 'CANCELLED'}
TERMINAL_STATUSES = {'DELIVERED', 'CANCELLED'}

# Regex for strict UTC timestamp YYYY-MM-DDTHH:MM:SSZ
UTC_PATTERN = re.compile(r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$')


def _parse_utc(ts: Any) -> datetime:
    """Parse strict UTC timestamp string to timezone-aware datetime.
    
    Args:
        ts: Input timestamp string.
    
    Returns:
        Timezone-aware UTC datetime object.
    
    Raises:
        ValueError: If input is not a string, not trimmed, or format mismatch.
    """
    if not isinstance(ts, str):
        raise ValueError("Timestamp must be a string")
    trimmed = ts.strip()
    if trimmed != ts:
        raise ValueError("Timestamp contains leading/trailing whitespace")
    if not UTC_PATTERN.match(trimmed):
        raise ValueError(f"Invalid timestamp format: {trimmed}")
    try:
        dt = datetime.strptime(trimmed, '%Y-%m-%dT%H:%M:%SZ')
        return dt.replace(tzinfo=timezone.utc)
    except ValueError as e:
        raise ValueError(f"Cannot parse timestamp: {trimmed}") from e


def _require_str(val: Any) -> str:
    """Require a non-empty, trimmed string.
    
    Args:
        val: Input value.
    
    Returns:
        Trimmed string.
    
    Raises:
        ValueError: If input is not a string, empty, or contains whitespace.
    """
    if not isinstance(val, str):
        raise ValueError(f"Expected string, got {type(val).__name__}")
    trimmed = val.strip()
    if trimmed != val:
        raise ValueError("String contains leading/trailing whitespace")
    if len(trimmed) == 0:
        raise ValueError("String is empty")
    return trimmed


class HarborFlowStore:
    """In-memory store for HarborFlow HF-V1 domain logic."""
    
    def __init__(self):
        self.reset()
    
    def reset(self) -> None:
        """Reset store to initial state."""
        self.orders: Dict[Tuple[str, str], Dict[str, Any]] = {}
        self.events: Dict[Tuple[str, str, str], Dict[str, Any]] = {}
        self.decisions: List[Dict[str, Any]] = []
    
    def import_orders(self, orders_list: List[Any]) -> Dict[str, int | List[Dict[str, Any]]]:
        """Import and validate orders.
        
        Args:
            orders_list: List of order dicts.
        
        Returns:
            Dict with accepted, duplicates counts and rejected list.
        """
        accepted = 0
        duplicates = 0
        rejected: List[Dict[str, Any]] = []
        
        for idx, record in enumerate(orders_list):
            # Validate record type
            if not isinstance(record, dict):
                rejected.append({'index': idx, 'code': 'invalid_record'})
                continue
            
            # Extract and validate required fields
            try:
                customer_id = _require_str(record.get('customer_id'))
                order_id = _require_str(record.get('order_id'))
                carrier = _require_str(record.get('carrier'))
                destination = _require_str(record.get('destination'))
                priority = _require_str(record.get('priority'))
                planned_delivery_at_raw = record.get('planned_delivery_at')
            except (ValueError, TypeError, AttributeError):
                rejected.append({'index': idx, 'code': 'invalid_record'})
                continue
            
            # Validate priority
            if priority not in VALID_PRIORITIES:
                rejected.append({'index': idx, 'code': 'invalid_priority'})
                continue
            
            # Validate timestamp
            try:
                planned_delivery_at = _parse_utc(planned_delivery_at_raw)
            except (ValueError, TypeError):
                rejected.append({'index': idx, 'code': 'invalid_timestamp'})
                continue
            
            # Normalize record for duplicate detection
            normalized = {
                'customer_id': customer_id,
                'order_id': order_id,
                'carrier': carrier,
                'destination': destination,
                'priority': priority,
                'planned_delivery_at': planned_delivery_at.strftime('%Y-%m-%dT%H:%M:%SZ')
            }
            
            key = (customer_id, order_id)
            if key in self.orders:
                existing = self.orders[key]
                # Compare normalized content
                existing_normalized = {
                    'customer_id': existing['customer_id'],
                    'order_id': existing['order_id'],
                    'carrier': existing['carrier'],
                    'destination': existing['destination'],
                    'priority': existing['priority'],
                    'planned_delivery_at': existing['planned_delivery_at']
                }
                if normalized == existing_normalized:
                    duplicates += 1
                else:
                    rejected.append({'index': idx, 'code': 'duplicate_conflict'})
            else:
                self.orders[key] = normalized
                accepted += 1
        
        return {
            'accepted': accepted,
            'duplicates': duplicates,
            'rejected': rejected
        }
    
    def import_events(self, events_list: List[Any]) -> Dict[str, int | List[Dict[str, Any]]]:
        """Import and validate events.
        
        Args:
            events_list: List of event dicts.
        
        Returns:
            Dict with accepted, duplicates counts and rejected list.
        """
        accepted = 0
        duplicates = 0
        rejected: List[Dict[str, Any]] = []
        
        for idx, record in enumerate(events_list):
            # Validate record type
            if not isinstance(record, dict):
                rejected.append({'index': idx, 'code': 'invalid_record'})
                continue
            
            # Extract and validate required fields - WRAPPED IN TRY/EXCEPT FOR PER-RECORD ERROR HANDLING
            try:
                customer_id = _require_str(record.get('customer_id'))
                order_id = _require_str(record.get('order_id'))
                event_id = _require_str(record.get('event_id'))
                event_time_raw = record.get('event_time')
                status = _require_str(record.get('status'))
            except (ValueError, TypeError, AttributeError):
                rejected.append({'index': idx, 'code': 'invalid_record'})
                continue
            
            # Validate status
            if status not in VALID_STATUSES:
                rejected.append({'index': idx, 'code': 'invalid_status'})
                continue
            
            # Check cross-customer isolation
            order_key = (customer_id, order_id)
            if order_key not in self.orders:
                rejected.append({'index': idx, 'code': 'unknown_order'})
                continue
            
            # Validate event_time
            try:
                event_time = _parse_utc(event_time_raw)
            except (ValueError, TypeError):
                rejected.append({'index': idx, 'code': 'invalid_timestamp'})
                continue
            
            # Handle optional eta
            eta_raw = record.get('eta')
            if eta_raw is not None:
                try:
                    eta = _parse_utc(eta_raw)
                except (ValueError, TypeError):
                    rejected.append({'index': idx, 'code': 'invalid_timestamp'})
                    continue
            else:
                eta = None
            
            # Handle optional note
            note_raw = record.get('note')
            if note_raw is not None:
                try:
                    note = _require_str(note_raw)
                    if len(note) > 2000:
                        rejected.append({'index': idx, 'code': 'invalid_record'})
                        continue
                except ValueError:
                    rejected.append({'index': idx, 'code': 'invalid_record'})
                    continue
            else:
                note = None
            
            # Normalize event for duplicate detection
            normalized = {
                'customer_id': customer_id,
                'order_id': order_id,
                'event_id': event_id,
                'event_time': event_time.strftime('%Y-%m-%dT%H:%M:%SZ'),
                'status': status,
                'eta': eta.strftime('%Y-%m-%dT%H:%M:%SZ') if eta else None,
                'note': note
            }
            
            # Rule 2: event_id is unique within customer_id
            key = (customer_id, event_id)
            if key in self.events:
                existing = self.events[key]
                existing_normalized = {
                    'customer_id': existing['customer_id'],
                    'order_id': existing['order_id'],
                    'event_id': existing['event_id'],
                    'event_time': existing['event_time'],
                    'status': existing['status'],
                    'eta': existing.get('eta'),
                    'note': existing.get('note')
                }
                if normalized == existing_normalized:
                    duplicates += 1
                else:
                    rejected.append({'index': idx, 'code': 'duplicate_conflict'})
            else:
                self.events[key] = normalized
                accepted += 1
        
        return {
            'accepted': accepted,
            'duplicates': duplicates,
            'rejected': rejected
        }
    
    def get_orders(self, customer_id: str) -> List[Dict[str, Any]]:
        """Get all orders for a customer with computed status and ETA.
        
        Args:
            customer_id: Customer identifier.
        
        Returns:
            List of order dicts sorted by order_id.
        """
        result = []
        
        # Get all orders for this customer
        for (cid, oid), order in self.orders.items():
            if cid == customer_id:
                events_for_order = [
                    ev for ev in self.events.values()
                    if ev['customer_id'] == cid and ev['order_id'] == oid
                ]
                
                # Sort events by (event_time, event_id) per Rule 4
                events_for_order.sort(key=lambda e: (e['event_time'], e['event_id']))
                
                if not events_for_order:
                    current_status = 'PLANNED'
                    latest_eta = order['planned_delivery_at']
                else:
                    latest_event = events_for_order[-1]
                    current_status = latest_event['status']
                    # Rule 5: ETA of the effective (latest) event if present, otherwise planned_delivery_at
                    latest_eta = latest_event.get('eta') or order['planned_delivery_at']
                
                result.append({
                    'customer_id': customer_id,
                    'order_id': oid,
                    'carrier': order['carrier'],
                    'destination': order['destination'],
                    'priority': order['priority'],
                    'planned_delivery_at': order['planned_delivery_at'],
                    'current_status': current_status,
                    'latest_eta': latest_eta
                })
        
        # Sort by order_id
        result.sort(key=lambda o: o['order_id'])
        return result
    
    def get_exceptions(self, customer_id: str) -> List[Dict[str, Any]]:
        """Get exceptions for a customer.
        
        Args:
            customer_id: Customer identifier.
        
        Returns:
            List of exception dicts sorted by order_id.
        """
        orders = self.get_orders(customer_id)
        exceptions = []
        
        for order in orders:
            current_status = order['current_status']
            if current_status in TERMINAL_STATUSES:
                continue
            
            planned_dt = _parse_utc(order['planned_delivery_at'])
            latest_eta_str = order['latest_eta']
            
            # Handle null eta (PLANNED status)
            if latest_eta_str is None or latest_eta_str == order['planned_delivery_at']:
                continue
            
            try:
                latest_eta_dt = _parse_utc(latest_eta_str)
            except ValueError:
                continue
            
            delay_seconds = (latest_eta_dt - planned_dt).total_seconds()
            delay_minutes = int(delay_seconds // 60)
            
            if delay_minutes < 30:
                continue
            elif delay_minutes < 90:
                severity = 'warning'
                proposed_action = 'request_update'
            else:
                severity = 'critical'
                proposed_action = 'notify_customer'
            
            exceptions.append({
                'customer_id': customer_id,
                'order_id': order['order_id'],
                'carrier': order['carrier'],
                'destination': order['destination'],
                'priority': order['priority'],
                'planned_delivery_at': order['planned_delivery_at'],
                'current_status': current_status,
                'latest_eta': order['latest_eta'],
                'delay_minutes': delay_minutes,
                'severity': severity,
                'proposed_action': proposed_action,
                'rule_version': RULE_VERSION
            })
        
        # Sort by order_id
        exceptions.sort(key=lambda e: e['order_id'])
        return exceptions
    
    def record_decision(self, customer_id: str, order_id: str, action: str,
                        reviewer: str, decision: str, reason: str) -> Dict[str, Any]:
        """Record a human decision on an exception.
        
        Args:
            customer_id: Customer identifier.
            order_id: Order identifier.
            action: Action to approve/reject.
            reviewer: Reviewer name.
            decision: Decision (approved/rejected).
            reason: Reason for decision.
        
        Returns:
            Dict with audit entry details.
        
        Raises:
            ValueError: If validation fails.
            LookupError: If exception/action mismatch.
        """
        # Validate inputs
        try:
            _require_str(customer_id)
            _require_str(order_id)
            _require_str(action)
            reviewer = _require_str(reviewer)
            decision = _require_str(decision)
            reason = _require_str(reason)
        except ValueError as e:
            raise ValueError(f"Invalid input: {e}")
        
        if decision not in ('approved', 'rejected'):
            raise ValueError("Decision must be 'approved' or 'rejected'")
        
        # Find matching exception
        exceptions = self.get_exceptions(customer_id)
        target_exception = None
        for exc in exceptions:
            if exc['order_id'] == order_id and exc['proposed_action'] == action:
                target_exception = exc
                break
        
        if not target_exception:
            raise LookupError(f"No active exception found for {customer_id}/{order_id} with action {action}")
        
        # Create audit entry
        recorded_at = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
        audit_entry = {
            'audit_id': len(self.decisions) + 1,
            'customer_id': customer_id,
            'order_id': order_id,
            'action': action,
            'reviewer': reviewer,
            'decision': decision,
            'reason': reason,
            'recorded_at': recorded_at,
            'external_notification_sent': False
        }
        
        self.decisions.append(audit_entry)
        return audit_entry
    
    def get_audit(self, customer_id: str) -> List[Dict[str, Any]]:
        """Get audit entries for a customer.
        
        Args:
            customer_id: Customer identifier.
        
        Returns:
            List of decision dicts sorted by audit_id.
        """
        result = [d for d in self.decisions if d['customer_id'] == customer_id]
        result.sort(key=lambda d: d['audit_id'])
        return result


def load_orders_csv(csv_path: Path | str) -> List[Dict[str, str]]:
    """Parse UTF-8 HarborFlow orders CSV into normalized batch JSON dicts without modifying source file."""
    with open(Path(csv_path), 'r', encoding='utf-8', newline='') as f:
        return [dict(row) for row in csv.DictReader(f)]


def load_events_jsonl(jsonl_path: Path | str) -> List[Any]:
    """Parse UTF-8 HarborFlow carrier events JSONL into list of records without modifying source file."""
    records: List[Any] = []
    with open(Path(jsonl_path), 'r', encoding='utf-8') as f:
        for line in f:
            stripped = line.strip()
            if stripped:
                records.append(json.loads(stripped))
    return records
