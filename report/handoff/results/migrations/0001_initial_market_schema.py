"""initial market schema

Revision ID: 0001
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    op.create_table('app_user',
    sa.Column('user_id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.Column('user_name', sa.String(length=50), nullable=False),
    sa.Column('email', sa.String(length=100), nullable=False),
    sa.Column('password_hash', sa.String(length=255), nullable=False),
    sa.Column('status', sa.String(length=15), server_default='Active', nullable=False),
    sa.CheckConstraint("email = btrim(email) AND email <> ''", name=op.f('ck_app_user_email_trimmed')),
    sa.CheckConstraint("password_hash ~ '[^[:space:]]'", name=op.f('ck_app_user_password_hash_nonblank')),
    sa.CheckConstraint("status IN ('Active', 'Inactive')", name=op.f('ck_app_user_status')),
    sa.CheckConstraint("user_name ~ '[^[:space:]]'", name=op.f('ck_app_user_user_name_nonblank')),
    sa.PrimaryKeyConstraint('user_id', name=op.f('pk_app_user'))
    )
    op.create_index('uq_app_user_email_lower', 'app_user', [sa.literal_column('lower(email)')], unique=True)
    op.create_table('equipment',
    sa.Column('equipment_id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.Column('equipment_name', sa.String(length=100), nullable=False),
    sa.Column('total_qty', sa.Integer(), nullable=False),
    sa.Column('status', sa.String(length=15), server_default='Active', nullable=False),
    sa.CheckConstraint("equipment_name ~ '[^[:space:]]'", name=op.f('ck_equipment_equipment_name_nonblank')),
    sa.CheckConstraint("status IN ('Active', 'Inactive')", name=op.f('ck_equipment_status')),
    sa.CheckConstraint('total_qty >= 0', name=op.f('ck_equipment_total_nonnegative')),
    sa.PrimaryKeyConstraint('equipment_id', name=op.f('pk_equipment'))
    )
    op.create_table('product_category',
    sa.Column('category_id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.Column('category_name', sa.String(length=50), nullable=False),
    sa.CheckConstraint("category_name ~ '[^[:space:]]'", name=op.f('ck_product_category_category_name_nonblank')),
    sa.PrimaryKeyConstraint('category_id', name=op.f('pk_product_category')),
    sa.UniqueConstraint('category_name', name=op.f('uq_product_category_category_name'))
    )
    op.create_table('sponsor',
    sa.Column('sponsor_id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.Column('sponsor_name', sa.String(length=100), nullable=False),
    sa.Column('contact_name', sa.String(length=50), nullable=True),
    sa.Column('phone', sa.String(length=20), nullable=True),
    sa.Column('email', sa.String(length=100), nullable=True),
    sa.Column('status', sa.String(length=15), server_default='Active', nullable=False),
    sa.CheckConstraint("sponsor_name ~ '[^[:space:]]'", name=op.f('ck_sponsor_sponsor_name_nonblank')),
    sa.CheckConstraint("status IN ('Active', 'Inactive')", name=op.f('ck_sponsor_status')),
    sa.PrimaryKeyConstraint('sponsor_id', name=op.f('pk_sponsor'))
    )
    op.create_table('venue',
    sa.Column('venue_id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.Column('venue_name', sa.String(length=100), nullable=False),
    sa.Column('postal_code', sa.String(length=6), nullable=True),
    sa.Column('address', sa.String(length=200), nullable=False),
    sa.Column('status', sa.String(length=15), server_default='Active', nullable=False),
    sa.CheckConstraint("address ~ '[^[:space:]]'", name=op.f('ck_venue_address_nonblank')),
    sa.CheckConstraint("status IN ('Active', 'Inactive')", name=op.f('ck_venue_status')),
    sa.CheckConstraint("venue_name ~ '[^[:space:]]'", name=op.f('ck_venue_venue_name_nonblank')),
    sa.PrimaryKeyConstraint('venue_id', name=op.f('pk_venue'))
    )
    op.create_table('market_event',
    sa.Column('market_id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.Column('venue_id', sa.BigInteger(), nullable=False),
    sa.Column('market_name', sa.String(length=100), nullable=False),
    sa.Column('description', sa.String(length=1000), nullable=True),
    sa.Column('start_date', sa.Date(), nullable=False),
    sa.Column('end_date', sa.Date(), nullable=False),
    sa.Column('application_start', sa.DateTime(timezone=True), nullable=False),
    sa.Column('application_end', sa.DateTime(timezone=True), nullable=False),
    sa.Column('status', sa.String(length=20), server_default='Planning', nullable=False),
    postgresql.ExcludeConstraint((sa.column('venue_id'), '='), (sa.text("daterange(start_date, end_date, '[]')"), '&&'), where=sa.text("status <> 'Cancelled'"), using='gist', name='ex_market_event_venue_dates'),
    sa.CheckConstraint("market_name ~ '[^[:space:]]'", name=op.f('ck_market_event_market_name_nonblank')),
    sa.CheckConstraint("status IN ('Planning', 'Applying', 'Ready', 'Ongoing', 'Finished', 'Cancelled')", name=op.f('ck_market_event_status')),
    sa.CheckConstraint('application_start <= application_end', name=op.f('ck_market_event_application_order')),
    sa.CheckConstraint('start_date <= end_date', name=op.f('ck_market_event_date_order')),
    sa.ForeignKeyConstraint(['venue_id'], ['venue.venue_id'], name=op.f('fk_market_event_venue_id_venue'), onupdate='RESTRICT', ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('market_id', name=op.f('pk_market_event'))
    )
    op.create_index('ix_market_event_venue_id', 'market_event', ['venue_id'], unique=False)
    op.create_table('user_role',
    sa.Column('user_id', sa.BigInteger(), nullable=False),
    sa.Column('role', sa.String(length=20), nullable=False),
    sa.CheckConstraint("role IN ('Customer', 'Vendor', 'Staff', 'Organizer')", name=op.f('ck_user_role_role')),
    sa.ForeignKeyConstraint(['user_id'], ['app_user.user_id'], name=op.f('fk_user_role_user_id_app_user'), onupdate='RESTRICT', ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('user_id', 'role', name=op.f('pk_user_role'))
    )
    op.create_table('vendor_profile',
    sa.Column('vendor_id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.Column('user_id', sa.BigInteger(), nullable=False),
    sa.Column('brand_name', sa.String(length=50), nullable=False),
    sa.Column('description', sa.String(length=500), nullable=True),
    sa.Column('phone', sa.String(length=20), nullable=False),
    sa.Column('status', sa.String(length=15), server_default='Active', nullable=False),
    sa.CheckConstraint("brand_name ~ '[^[:space:]]'", name=op.f('ck_vendor_profile_brand_name_nonblank')),
    sa.CheckConstraint("phone ~ '[^[:space:]]'", name=op.f('ck_vendor_profile_phone_nonblank')),
    sa.CheckConstraint("status IN ('Active', 'Inactive')", name=op.f('ck_vendor_profile_status')),
    sa.ForeignKeyConstraint(['user_id'], ['app_user.user_id'], name=op.f('fk_vendor_profile_user_id_app_user'), onupdate='RESTRICT', ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('vendor_id', name=op.f('pk_vendor_profile')),
    sa.UniqueConstraint('user_id', name=op.f('uq_vendor_profile_user_id'))
    )
    op.create_table('booth',
    sa.Column('booth_id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.Column('market_id', sa.BigInteger(), nullable=False),
    sa.Column('booth_no', sa.String(length=20), nullable=False),
    sa.Column('area', sa.String(length=50), nullable=True),
    sa.Column('rental_fee', sa.Numeric(precision=10, scale=2), nullable=False),
    sa.Column('status', sa.String(length=15), server_default='Open', nullable=False),
    sa.CheckConstraint("booth_no ~ '[^[:space:]]'", name=op.f('ck_booth_booth_no_nonblank')),
    sa.CheckConstraint("rental_fee >= 0 AND rental_fee <> 'NaN'::numeric", name=op.f('ck_booth_rental_fee_nonnegative')),
    sa.CheckConstraint("status IN ('Open', 'Closed')", name=op.f('ck_booth_status')),
    sa.ForeignKeyConstraint(['market_id'], ['market_event.market_id'], name=op.f('fk_booth_market_id_market_event'), onupdate='RESTRICT', ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('booth_id', name=op.f('pk_booth')),
    sa.UniqueConstraint('market_id', 'booth_no', name=op.f('uq_booth_market_id_booth_no'))
    )
    op.create_table('booth_application',
    sa.Column('application_id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.Column('vendor_id', sa.BigInteger(), nullable=False),
    sa.Column('market_id', sa.BigInteger(), nullable=False),
    sa.Column('apply_time', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('application_note', sa.String(length=500), nullable=True),
    sa.Column('status', sa.String(length=20), server_default='Pending', nullable=False),
    sa.CheckConstraint("status IN ('Pending', 'Approved', 'Waitlisted', 'Rejected', 'Cancelled')", name=op.f('ck_booth_application_status')),
    sa.ForeignKeyConstraint(['market_id'], ['market_event.market_id'], name=op.f('fk_booth_application_market_id_market_event'), onupdate='RESTRICT', ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['vendor_id'], ['vendor_profile.vendor_id'], name=op.f('fk_booth_application_vendor_id_vendor_profile'), onupdate='RESTRICT', ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('application_id', name=op.f('pk_booth_application')),
    sa.UniqueConstraint('vendor_id', 'market_id', name=op.f('uq_booth_application_vendor_id_market_id'))
    )
    op.create_table('event_equipment',
    sa.Column('market_id', sa.BigInteger(), nullable=False),
    sa.Column('equipment_id', sa.BigInteger(), nullable=False),
    sa.Column('qty', sa.Integer(), nullable=False),
    sa.CheckConstraint('qty > 0', name=op.f('ck_event_equipment_qty_positive')),
    sa.ForeignKeyConstraint(['equipment_id'], ['equipment.equipment_id'], name=op.f('fk_event_equipment_equipment_id_equipment'), onupdate='RESTRICT', ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['market_id'], ['market_event.market_id'], name=op.f('fk_event_equipment_market_id_market_event'), onupdate='RESTRICT', ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('market_id', 'equipment_id', name=op.f('pk_event_equipment'))
    )
    op.create_table('event_session',
    sa.Column('session_id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.Column('market_id', sa.BigInteger(), nullable=False),
    sa.Column('session_date', sa.Date(), nullable=False),
    sa.Column('start_time', sa.Time(), nullable=False),
    sa.Column('end_time', sa.Time(), nullable=False),
    postgresql.ExcludeConstraint((sa.column('market_id'), '='), (sa.text("tsrange(session_date + start_time, session_date + end_time, '[)')"), '&&'), using='gist', name='ex_event_session_market_time'),
    sa.CheckConstraint('start_time < end_time', name=op.f('ck_event_session_time_order')),
    sa.ForeignKeyConstraint(['market_id'], ['market_event.market_id'], name=op.f('fk_event_session_market_id_market_event'), onupdate='RESTRICT', ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('session_id', name=op.f('pk_event_session'))
    )
    op.create_index('ix_event_session_market_date', 'event_session', ['market_id', 'session_date'], unique=False)
    op.create_table('event_sponsor',
    sa.Column('market_id', sa.BigInteger(), nullable=False),
    sa.Column('sponsor_id', sa.BigInteger(), nullable=False),
    sa.Column('sponsor_amount', sa.Numeric(precision=12, scale=2), server_default='0', nullable=False),
    sa.Column('sponsor_content', sa.String(length=500), nullable=True),
    sa.CheckConstraint("sponsor_amount > 0 OR coalesce(sponsor_content ~ '[^[:space:]]', false)", name=op.f('ck_event_sponsor_has_contribution')),
    sa.CheckConstraint("sponsor_amount >= 0 AND sponsor_amount <> 'NaN'::numeric", name=op.f('ck_event_sponsor_sponsor_amount_nonnegative')),
    sa.ForeignKeyConstraint(['market_id'], ['market_event.market_id'], name=op.f('fk_event_sponsor_market_id_market_event'), onupdate='RESTRICT', ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['sponsor_id'], ['sponsor.sponsor_id'], name=op.f('fk_event_sponsor_sponsor_id_sponsor'), onupdate='RESTRICT', ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('market_id', 'sponsor_id', name=op.f('pk_event_sponsor'))
    )
    op.create_table('product',
    sa.Column('product_id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.Column('vendor_id', sa.BigInteger(), nullable=False),
    sa.Column('category_id', sa.BigInteger(), nullable=False),
    sa.Column('product_name', sa.String(length=100), nullable=False),
    sa.Column('description', sa.String(length=500), nullable=True),
    sa.Column('base_price', sa.Numeric(precision=10, scale=2), nullable=False),
    sa.Column('status', sa.String(length=15), server_default='Active', nullable=False),
    sa.CheckConstraint("base_price >= 0 AND base_price <> 'NaN'::numeric", name=op.f('ck_product_base_price_nonnegative')),
    sa.CheckConstraint("product_name ~ '[^[:space:]]'", name=op.f('ck_product_product_name_nonblank')),
    sa.CheckConstraint("status IN ('Active', 'Inactive')", name=op.f('ck_product_status')),
    sa.ForeignKeyConstraint(['category_id'], ['product_category.category_id'], name=op.f('fk_product_category_id_product_category'), onupdate='RESTRICT', ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['vendor_id'], ['vendor_profile.vendor_id'], name=op.f('fk_product_vendor_id_vendor_profile'), onupdate='RESTRICT', ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('product_id', name=op.f('pk_product'))
    )
    op.create_table('staff_assignment',
    sa.Column('market_id', sa.BigInteger(), nullable=False),
    sa.Column('user_id', sa.BigInteger(), nullable=False),
    sa.Column('duty', sa.String(length=100), nullable=False),
    sa.CheckConstraint("duty ~ '[^[:space:]]'", name=op.f('ck_staff_assignment_duty_nonblank')),
    sa.ForeignKeyConstraint(['market_id'], ['market_event.market_id'], name=op.f('fk_staff_assignment_market_id_market_event'), onupdate='RESTRICT', ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['user_id'], ['app_user.user_id'], name=op.f('fk_staff_assignment_user_id_app_user'), onupdate='RESTRICT', ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('market_id', 'user_id', name=op.f('pk_staff_assignment'))
    )
    op.create_table('booth_assignment',
    sa.Column('assignment_id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.Column('application_id', sa.BigInteger(), nullable=False),
    sa.Column('booth_id', sa.BigInteger(), nullable=False),
    sa.Column('assigned_time', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('status', sa.String(length=15), server_default='Active', nullable=False),
    sa.CheckConstraint("status IN ('Active', 'Cancelled')", name=op.f('ck_booth_assignment_status')),
    sa.ForeignKeyConstraint(['application_id'], ['booth_application.application_id'], name=op.f('fk_booth_assignment_application_id_booth_application'), onupdate='RESTRICT', ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['booth_id'], ['booth.booth_id'], name=op.f('fk_booth_assignment_booth_id_booth'), onupdate='RESTRICT', ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('assignment_id', name=op.f('pk_booth_assignment'))
    )
    op.create_index('ix_booth_assignment_booth_id', 'booth_assignment', ['booth_id'], unique=False)
    op.create_index('uq_booth_assignment_active_application', 'booth_assignment', ['application_id'], unique=True, postgresql_where=sa.text("status = 'Active'"))
    op.create_index('uq_booth_assignment_active_booth', 'booth_assignment', ['booth_id'], unique=True, postgresql_where=sa.text("status = 'Active'"))
    op.create_table('customer_order',
    sa.Column('order_id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.Column('user_id', sa.BigInteger(), nullable=False),
    sa.Column('assignment_id', sa.BigInteger(), nullable=False),
    sa.Column('order_time', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('completed_time', sa.DateTime(timezone=True), nullable=True),
    sa.Column('cancelled_time', sa.DateTime(timezone=True), nullable=True),
    sa.Column('status', sa.String(length=15), server_default='Pending', nullable=False),
    sa.Column('total_amount', sa.Numeric(precision=12, scale=2), nullable=False),
    sa.Column('request_token', sa.Uuid(), nullable=False),
    sa.CheckConstraint("(status = 'Completed') = (completed_time IS NOT NULL) AND (status = 'Cancelled') = (cancelled_time IS NOT NULL)", name=op.f('ck_customer_order_state_timestamps')),
    sa.CheckConstraint("status IN ('Pending', 'Completed', 'Cancelled')", name=op.f('ck_customer_order_status')),
    sa.CheckConstraint("total_amount >= 0 AND total_amount <> 'NaN'::numeric", name=op.f('ck_customer_order_total_amount_nonnegative')),
    sa.CheckConstraint('(completed_time IS NULL OR completed_time >= order_time) AND (cancelled_time IS NULL OR cancelled_time >= order_time)', name=op.f('ck_customer_order_timestamp_order')),
    sa.ForeignKeyConstraint(['assignment_id'], ['booth_assignment.assignment_id'], name=op.f('fk_customer_order_assignment_id_booth_assignment'), onupdate='RESTRICT', ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['user_id'], ['app_user.user_id'], name=op.f('fk_customer_order_user_id_app_user'), onupdate='RESTRICT', ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('order_id', name=op.f('pk_customer_order')),
    sa.UniqueConstraint('user_id', 'request_token', name=op.f('uq_customer_order_user_id_request_token'))
    )
    op.create_index('ix_customer_order_assignment_time', 'customer_order', ['assignment_id', 'order_time'], unique=False)
    op.create_table('inventory',
    sa.Column('assignment_id', sa.BigInteger(), nullable=False),
    sa.Column('product_id', sa.BigInteger(), nullable=False),
    sa.Column('stocked_qty', sa.Integer(), nullable=False),
    sa.Column('remaining_qty', sa.Integer(), nullable=False),
    sa.Column('selling_price', sa.Numeric(precision=10, scale=2), nullable=False),
    sa.Column('status', sa.String(length=15), server_default='OnSale', nullable=False),
    sa.CheckConstraint("selling_price >= 0 AND selling_price <> 'NaN'::numeric", name=op.f('ck_inventory_selling_price_nonnegative')),
    sa.CheckConstraint("status IN ('OnSale', 'OffSale')", name=op.f('ck_inventory_status')),
    sa.CheckConstraint('remaining_qty BETWEEN 0 AND stocked_qty', name=op.f('ck_inventory_remaining_range')),
    sa.CheckConstraint('stocked_qty >= 0', name=op.f('ck_inventory_stocked_nonnegative')),
    sa.ForeignKeyConstraint(['assignment_id'], ['booth_assignment.assignment_id'], name=op.f('fk_inventory_assignment_id_booth_assignment'), onupdate='RESTRICT', ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['product_id'], ['product.product_id'], name=op.f('fk_inventory_product_id_product'), onupdate='RESTRICT', ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('assignment_id', 'product_id', name=op.f('pk_inventory'))
    )
    op.create_table('order_item',
    sa.Column('order_id', sa.BigInteger(), nullable=False),
    sa.Column('product_id', sa.BigInteger(), nullable=False),
    sa.Column('unit_price', sa.Numeric(precision=10, scale=2), nullable=False),
    sa.Column('qty', sa.Integer(), nullable=False),
    sa.CheckConstraint("unit_price >= 0 AND unit_price <> 'NaN'::numeric", name=op.f('ck_order_item_unit_price_nonnegative')),
    sa.CheckConstraint('qty > 0', name=op.f('ck_order_item_qty_positive')),
    sa.ForeignKeyConstraint(['order_id'], ['customer_order.order_id'], name=op.f('fk_order_item_order_id_customer_order'), onupdate='RESTRICT', ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['product_id'], ['product.product_id'], name=op.f('fk_order_item_product_id_product'), onupdate='RESTRICT', ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('order_id', 'product_id', name=op.f('pk_order_item'))
    )
    op.execute("""
        CREATE FUNCTION enforce_event_session_schedule() RETURNS trigger
        LANGUAGE plpgsql AS $$
        DECLARE
            event market_event%ROWTYPE;
        BEGIN
            SELECT * INTO event FROM market_event WHERE market_id = NEW.market_id FOR UPDATE;
            IF NOT FOUND THEN
                RETURN NEW;
            END IF;
            IF NEW.session_date NOT BETWEEN event.start_date AND event.end_date THEN
                RAISE EXCEPTION 'session outside the market dates'
                    USING ERRCODE = '23514', CONSTRAINT = 'ck_event_session_market_dates';
            END IF;
            IF event.application_end >= timezone('Asia/Taipei', NEW.session_date + NEW.start_time) THEN
                RAISE EXCEPTION 'applications must close before the first session'
                    USING ERRCODE = '23514', CONSTRAINT = 'ck_event_session_application_deadline';
            END IF;
            RETURN NEW;
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER check_event_session_schedule
        BEFORE INSERT OR UPDATE OF market_id, session_date, start_time ON event_session
        FOR EACH ROW EXECUTE FUNCTION enforce_event_session_schedule()
    """)
    op.execute("""
        CREATE FUNCTION enforce_market_session_schedule() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM event_session
                WHERE market_id = NEW.market_id
                  AND session_date NOT BETWEEN NEW.start_date AND NEW.end_date
            ) THEN
                RAISE EXCEPTION 'market dates exclude an existing session'
                    USING ERRCODE = '23514', CONSTRAINT = 'ck_event_session_market_dates';
            END IF;
            IF EXISTS (
                SELECT 1 FROM event_session
                WHERE market_id = NEW.market_id
                  AND NEW.application_end >= timezone('Asia/Taipei', session_date + start_time)
            ) THEN
                RAISE EXCEPTION 'application deadline reaches an existing session'
                    USING ERRCODE = '23514', CONSTRAINT = 'ck_event_session_application_deadline';
            END IF;
            RETURN NEW;
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER check_market_session_schedule
        BEFORE UPDATE OF start_date, end_date, application_end ON market_event
        FOR EACH ROW EXECUTE FUNCTION enforce_market_session_schedule()
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER check_market_session_schedule ON market_event")
    op.execute("DROP FUNCTION enforce_market_session_schedule()")
    op.execute("DROP TRIGGER check_event_session_schedule ON event_session")
    op.execute("DROP FUNCTION enforce_event_session_schedule()")
    op.drop_table('order_item')
    op.drop_table('inventory')
    op.drop_index('ix_customer_order_assignment_time', table_name='customer_order')
    op.drop_table('customer_order')
    op.drop_index('uq_booth_assignment_active_booth', table_name='booth_assignment', postgresql_where=sa.text("status = 'Active'"))
    op.drop_index('uq_booth_assignment_active_application', table_name='booth_assignment', postgresql_where=sa.text("status = 'Active'"))
    op.drop_index('ix_booth_assignment_booth_id', table_name='booth_assignment')
    op.drop_table('booth_assignment')
    op.drop_table('staff_assignment')
    op.drop_table('product')
    op.drop_table('event_sponsor')
    op.drop_index('ix_event_session_market_date', table_name='event_session')
    op.drop_table('event_session')
    op.drop_table('event_equipment')
    op.drop_table('booth_application')
    op.drop_table('booth')
    op.drop_table('vendor_profile')
    op.drop_table('user_role')
    op.drop_index('ix_market_event_venue_id', table_name='market_event')
    op.drop_table('market_event')
    op.drop_table('venue')
    op.drop_table('sponsor')
    op.drop_table('product_category')
    op.drop_table('equipment')
    op.drop_index('uq_app_user_email_lower', table_name='app_user')
    op.drop_table('app_user')
    # ### end Alembic commands ###
