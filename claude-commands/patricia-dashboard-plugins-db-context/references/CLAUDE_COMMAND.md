# Command: db_context

Get context on key supabase tables. By default, you need to get context for all tables. if $ARGUMENT is specified, you must get context for that table. 

##Business Context
Pathway Intelligence helps restaurants run procurement end to end by forecasting sales and working backwards to figure out a purchase order guide to buy food supplies


##Project Details
[                                                   
       {
         "id": "iuprdbucchsspqebmkmx",
         "organization_id": "mwcgemicosmutanzswip",
         "name": "Procurement",
         "region": "us-west-1",
         "status": "ACTIVE_HEALTHY",
         "database": {
           "host": "db.iuprdbucchsspqebmkmx.supabase.co",
           "version": "17.4.1.064",
           "postgres_engine": "17",
           "release_channel": "ga"
         },
         "created_at": "2025-08-04T17:23:49.483149Z"
       }
     ]

##Steps
1. If $ARGUMENT is provided, run context queries for that specific table
2. If no $ARGUMENT is provided, run context queries for all key tables
3. For each table, execute the following queries to get comprehensive context:
   - Column information (structure, types, constraints)
   - Foreign key relationships
   - RLS policies
   - Indexes
   - Primary keys
   - Check constraints
   - Sample data

##Queries to run

For each table, execute these 7 queries:

**1. Column Information:**
```sql
SELECT 
    column_name,
    data_type,
    is_nullable,
    column_default,
    character_maximum_length,
    numeric_precision,
    numeric_scale,
    ordinal_position
FROM information_schema.columns 
WHERE table_schema = 'public' AND table_name = '{table_name}'
ORDER BY ordinal_position;
```

**2. Foreign Key Constraints:**
```sql
SELECT 
    tc.constraint_name,
    tc.table_name,
    kcu.column_name,
    ccu.table_name AS foreign_table_name,
    ccu.column_name AS foreign_column_name,
    rc.update_rule,
    rc.delete_rule
FROM information_schema.table_constraints tc
JOIN information_schema.key_column_usage kcu 
    ON tc.constraint_name = kcu.constraint_name
JOIN information_schema.constraint_column_usage ccu 
    ON ccu.constraint_name = tc.constraint_name
JOIN information_schema.referential_constraints rc 
    ON tc.constraint_name = rc.constraint_name
WHERE tc.constraint_type = 'FOREIGN KEY' 
    AND tc.table_name = '{table_name}';
```


**3. Primary Key Information:**
```sql
SELECT 
    tc.constraint_name,
    kcu.column_name
FROM information_schema.table_constraints tc
JOIN information_schema.key_column_usage kcu 
    ON tc.constraint_name = kcu.constraint_name
WHERE tc.constraint_type = 'PRIMARY KEY' 
    AND tc.table_name = '{table_name}';
```

**4. Sample Data:**
```sql
SELECT * FROM {table_name} LIMIT 1;
```

##Key Tables
- ingredients
- recipes
- restaurant_distributors_sku
- distributor_skus
- distributors
- weekly_forecasts
- restaurant_locations
- restaurant_businesses

