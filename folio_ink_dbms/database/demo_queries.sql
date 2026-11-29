select title, price, stock from book order by price desc;

select * from v_book_catalog where lower(title) like '%sapiens%';

select o.order_ref, c.customer_name, oi.book_title, oi.qty, oi.unit_price
from orders o
join customer c on c.customer_id = o.customer_id
join order_item oi on oi.order_id = o.order_id;

select g.genre_name, count(b.book_id) as book_count, round(avg(b.price), 2) as avg_price
from genre g
left join book b on b.genre_id = g.genre_id
group by g.genre_name
order by book_count desc;

select a.author_name, count(*) as titles
from book b
join author a on a.author_id = b.author_id
group by a.author_name
having count(*) > 1;

select title, price from book where price > (select avg(price) from book);

select customer_name from customer
where customer_id in (select customer_id from orders where status = 'shipped');

select b.title from book b
where exists (select 1 from review r where r.book_id = b.book_id and r.is_visible = 1);

select status, count(*) as orders, sum(total) as revenue
from v_order_summary
group by status;

select * from v_low_stock;

select * from v_top_rated_books order by avg_rating desc;

update book set price = price - 20 where book_id = 2;

select book_id, old_price, new_price from book_price_audit;

rollback;

select stock from book where book_id = 1;

savepoint before_order;

declare
    v_order_id number;
begin
    create_order('Demo User', 'demo@example.com', null, '5 Park Street', 'Delhi', 'Delhi', '110001', 'UPI', 'WELCOME10', v_order_id);
    add_order_item(v_order_id, 1, 2);
    dbms_output.put_line('order id: ' || v_order_id || ', total: ' || fn_order_total(v_order_id));
end;
/

select stock from book where book_id = 1;

select uses_left from promo_code where code = 'WELCOME10';

rollback to before_order;

select stock from book where book_id = 1;

select uses_left from promo_code where code = 'WELCOME10';

declare
    v_order_id number;
begin
    savepoint sp_order;
    create_order('Demo Two', 'demo2@example.com', null, '9 Lake Road', 'Pune', 'Maharashtra', '411001', 'COD', null, v_order_id);
    add_order_item(v_order_id, 1, 1);
    add_order_item(v_order_id, 2, 100000);
    commit;
exception
    when others then
        rollback to sp_order;
        dbms_output.put_line('order cancelled: ' || sqlerrm);
end;
/

select count(*) as customers_created from customer where email = 'demo2@example.com';

select stock from book where book_id = 1;

declare
    v_order_id number;
begin
    create_order('Demo Three', 'demo3@example.com', null, '2 Hill View', 'Jaipur', 'Rajasthan', '302001', 'CARD', null, v_order_id);
    add_order_item(v_order_id, 3, 1);
    commit;
end;
/

select order_ref, status, total from v_order_summary where email = 'demo3@example.com';

update orders set status = 'cancelled' where order_ref = (select order_ref from v_order_summary where email = 'demo3@example.com');

select stock from book where book_id = 3;

rollback;
