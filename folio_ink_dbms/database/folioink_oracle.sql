create table genre (
    genre_id    number generated always as identity primary key,
    genre_name  varchar2(50) not null,
    description varchar2(200),
    created_at  date default sysdate not null,
    constraint uq_genre_name unique (genre_name)
);

create table author (
    author_id   number generated always as identity primary key,
    author_name varchar2(100) not null,
    bio         varchar2(300),
    created_at  date default sysdate not null
);

create table publisher (
    publisher_id   number generated always as identity primary key,
    publisher_name varchar2(100) not null,
    constraint uq_publisher_name unique (publisher_name)
);

create table book (
    book_id      number generated always as identity primary key,
    title        varchar2(200) not null,
    author_id    number not null,
    genre_id     number not null,
    publisher_id number,
    isbn         varchar2(20),
    pub_year     number(4),
    pages        number(5),
    language     varchar2(30) default 'English' not null,
    description  varchar2(1000),
    price        number(8,2) not null,
    orig_price   number(8,2),
    stock        number(5) default 0 not null,
    badge        varchar2(20),
    cover_color  varchar2(7) default '#2a3a4e',
    spine_color  varchar2(7) default '#1a2a3e',
    image_path   varchar2(200),
    is_active    number(1) default 1 not null,
    is_featured  number(1) default 0 not null,
    created_at   date default sysdate not null,
    constraint fk_book_author    foreign key (author_id)    references author (author_id),
    constraint fk_book_genre     foreign key (genre_id)     references genre (genre_id),
    constraint fk_book_publisher foreign key (publisher_id) references publisher (publisher_id),
    constraint uq_book_isbn      unique (isbn),
    constraint ck_book_price     check (price > 0),
    constraint ck_book_orig      check (orig_price is null or orig_price >= price),
    constraint ck_book_stock     check (stock >= 0),
    constraint ck_book_pages     check (pages is null or pages > 0),
    constraint ck_book_active    check (is_active in (0, 1)),
    constraint ck_book_featured  check (is_featured in (0, 1))
);

create table customer (
    customer_id   number generated always as identity primary key,
    customer_name varchar2(100) not null,
    email         varchar2(100) not null,
    phone         varchar2(15),
    created_at    date default sysdate not null,
    constraint uq_customer_email unique (email),
    constraint ck_customer_email check (regexp_like(email, '^[^@]+@[^@]+\.[^@]+$'))
);

create table promo_code (
    promo_id     number generated always as identity primary key,
    code         varchar2(20) not null,
    discount_pct number(3) default 10 not null,
    uses_left    number(6) default 100 not null,
    is_active    number(1) default 1 not null,
    created_at   date default sysdate not null,
    constraint uq_promo_code     unique (code),
    constraint ck_promo_pct      check (discount_pct between 1 and 100),
    constraint ck_promo_uses     check (uses_left >= 0),
    constraint ck_promo_active   check (is_active in (0, 1))
);

create table orders (
    order_id     number generated always as identity primary key,
    order_ref    varchar2(20) not null,
    customer_id  number not null,
    promo_id     number,
    discount_pct number(3) default 0 not null,
    ship_address varchar2(200) not null,
    ship_city    varchar2(50) not null,
    ship_state   varchar2(50) not null,
    ship_pincode varchar2(6) not null,
    payment_mode varchar2(15) default 'COD' not null,
    status       varchar2(15) default 'pending' not null,
    notes        varchar2(300),
    created_at   date default sysdate not null,
    constraint uq_orders_ref      unique (order_ref),
    constraint fk_orders_customer foreign key (customer_id) references customer (customer_id),
    constraint fk_orders_promo    foreign key (promo_id)    references promo_code (promo_id),
    constraint ck_orders_discount check (discount_pct between 0 and 100),
    constraint ck_orders_pincode  check (regexp_like(ship_pincode, '^[0-9]{6}$')),
    constraint ck_orders_payment  check (payment_mode in ('COD', 'UPI', 'CARD', 'NETBANKING')),
    constraint ck_orders_status   check (status in ('pending', 'processing', 'shipped', 'delivered', 'cancelled'))
);

create table order_item (
    order_item_id number generated always as identity primary key,
    order_id      number not null,
    book_id       number,
    book_title    varchar2(200) not null,
    book_author   varchar2(100) not null,
    unit_price    number(8,2) not null,
    qty           number(3) default 1 not null,
    constraint fk_item_order foreign key (order_id) references orders (order_id) on delete cascade,
    constraint fk_item_book  foreign key (book_id)  references book (book_id) on delete set null,
    constraint ck_item_price check (unit_price > 0),
    constraint ck_item_qty   check (qty > 0)
);

create unique index uq_item_order_book on order_item (order_id, nvl(book_id, -order_item_id));

create table book_request (
    request_id     number generated always as identity primary key,
    requester_name varchar2(100) not null,
    email          varchar2(100) not null,
    phone          varchar2(15),
    book_title     varchar2(200),
    author_name    varchar2(100),
    description    varchar2(1000) not null,
    budget         varchar2(50),
    ref_image      varchar2(200),
    status         varchar2(15) default 'pending' not null,
    admin_note     varchar2(300),
    created_at     date default sysdate not null,
    constraint ck_request_status check (status in ('pending', 'sourcing', 'fulfilled', 'unavailable'))
);

create table review (
    review_id      number generated always as identity primary key,
    book_id        number not null,
    reviewer_name  varchar2(100) not null,
    reviewer_email varchar2(100) not null,
    rating         number(1) not null,
    body           varchar2(1000) not null,
    is_visible     number(1) default 0 not null,
    created_at     date default sysdate not null,
    constraint fk_review_book foreign key (book_id) references book (book_id) on delete cascade,
    constraint ck_review_rating  check (rating between 1 and 5),
    constraint ck_review_visible check (is_visible in (0, 1))
);

create table book_price_audit (
    audit_id   number generated always as identity primary key,
    book_id    number not null,
    old_price  number(8,2) not null,
    new_price  number(8,2) not null,
    changed_at date default sysdate not null,
    constraint fk_audit_book foreign key (book_id) references book (book_id)
);

create sequence seq_order_ref start with 100002 increment by 1 nocache;

insert into genre (genre_name, description) values ('Fiction', 'Literary fiction, contemporary and classic novels');
insert into genre (genre_name, description) values ('Non-Fiction', 'Essays, journalism, popular non-fiction');
insert into genre (genre_name, description) values ('Mystery', 'Crime, thriller, detective fiction');
insert into genre (genre_name, description) values ('Science', 'Popular science, nature, technology');
insert into genre (genre_name, description) values ('Biography', 'Memoir, autobiography, life stories');
insert into genre (genre_name, description) values ('History', 'World history, social history, politics');

insert into author (author_name, bio) values ('Matt Haig', 'British author known for novels about mental health and wonder.');
insert into author (author_name, bio) values ('Tara Westover', 'American memoirist and historian.');
insert into author (author_name, bio) values ('Daniel Kahneman', 'Nobel laureate in Economics, behavioural psychologist.');
insert into author (author_name, bio) values ('Richard Osman', 'British television presenter and crime novelist.');
insert into author (author_name, bio) values ('Yuval Noah Harari', 'Israeli public intellectual and history professor.');
insert into author (author_name, bio) values ('Stephen Hawking', 'Theoretical physicist and cosmologist.');
insert into author (author_name, bio) values ('Douglas Adams', 'British author and satirist.');
insert into author (author_name, bio) values ('Michelle Obama', 'Former First Lady of the United States.');
insert into author (author_name, bio) values ('Gillian Flynn', 'American author and screenwriter.');
insert into author (author_name, bio) values ('Walter Isaacson', 'American author and journalist.');
insert into author (author_name, bio) values ('Eckhart Tolle', 'German-born spiritual teacher and author.');
insert into author (author_name, bio) values ('George Orwell', 'English novelist, essayist and critic.');

insert into publisher (publisher_name) values ('Canongate');
insert into publisher (publisher_name) values ('Random House');
insert into publisher (publisher_name) values ('Farrar Straus');
insert into publisher (publisher_name) values ('Viking');
insert into publisher (publisher_name) values ('Harper Collins');
insert into publisher (publisher_name) values ('Bantam Books');
insert into publisher (publisher_name) values ('Pan Books');
insert into publisher (publisher_name) values ('Crown Publishing');
insert into publisher (publisher_name) values ('Simon & Schuster');
insert into publisher (publisher_name) values ('New World Library');
insert into publisher (publisher_name) values ('Secker & Warburg');

insert into book (title, author_id, genre_id, publisher_id, isbn, pub_year, pages, description, price, orig_price, stock, badge, cover_color, spine_color, image_path, is_featured) values ('The Midnight Library', 1, 1, 1, '978-0-525-55947-4', 2020, 304, 'Between life and death there is a library, and within that library, the shelves go on forever. Every book provides a chance to try another life you could have lived.', 399, 499, 12, 'Bestseller', '#2a4a5e', '#1a3448', null, 1);
insert into book (title, author_id, genre_id, publisher_id, isbn, pub_year, pages, description, price, orig_price, stock, badge, cover_color, spine_color, image_path, is_featured) values ('Educated', 2, 5, 2, '978-0-399-59050-4', 2018, 334, 'A memoir about a young girl who, kept out of school, leaves her survivalist family and goes on to earn a PhD from Cambridge University.', 449, 599, 8, 'Award Winner', '#4a2a2e', '#3a1a1e', 'uploads/books/e7307fb109f14363a3a220240d60be5e.jpg', 1);
insert into book (title, author_id, genre_id, publisher_id, isbn, pub_year, pages, description, price, orig_price, stock, badge, cover_color, spine_color, image_path, is_featured) values ('Thinking, Fast and Slow', 3, 2, 3, '978-0-374-27563-1', 2011, 499, 'Maps the two systems that drive the way we think - System 1 (fast, intuitive) and System 2 (slow, deliberate).', 549, 699, 15, 'Bestseller', '#2a3a4e', '#1a2a3e', 'uploads/books/31135105333b4ba686d28f74f1d70e8d.jpg', 1);
insert into book (title, author_id, genre_id, publisher_id, isbn, pub_year, pages, description, price, orig_price, stock, badge, cover_color, spine_color, image_path, is_featured) values ('The Thursday Murder Club', 4, 3, 4, '978-0-241-42504-2', 2020, 368, 'Four unlikely retirees meet weekly to investigate old unsolved murders - until a real one lands on their doorstep.', 349, 449, 20, null, '#3a2a4e', '#2a1a3e', 'uploads/books/cee17c6be7b045d3b9fae86299254894.jpg', 1);
insert into book (title, author_id, genre_id, publisher_id, isbn, pub_year, pages, description, price, orig_price, stock, badge, cover_color, spine_color, image_path, is_featured) values ('Sapiens', 5, 6, 5, '978-0-06-231609-7', 2011, 443, 'A brief history of humankind - how Homo sapiens came to dominate the planet from the Stone Age to the twenty-first century.', 499, 649, 25, 'Bestseller', '#3a4a2a', '#2a3a1a', 'uploads/books/923abdbd913c478fbfc43ba40c491635.jpg', 1);
insert into book (title, author_id, genre_id, publisher_id, isbn, pub_year, pages, description, price, orig_price, stock, badge, cover_color, spine_color, image_path, is_featured) values ('A Brief History of Time', 6, 4, 6, '978-0-553-38016-3', 1988, 212, 'From the Big Bang to black holes, Hawking takes us on a tour of the universe. Accessible yet profound.', 329, 399, 18, 'Classic', '#1a1a3e', '#0a0a2e', 'uploads/books/2b38fd7fe87a484aab541d3313a6d3e3.jpg', 1);
insert into book (title, author_id, genre_id, publisher_id, isbn, pub_year, pages, description, price, orig_price, stock, badge, cover_color, spine_color, image_path, is_featured) values ('The Hitchhiker''s Guide', 7, 1, 7, '978-0-345-39180-3', 1979, 193, 'Seconds before Earth is demolished for a galactic freeway, Arthur Dent is swept into a universe of improbability and wonder.', 299, 350, 30, 'Classic', '#2a3e2a', '#1a2e1a', 'uploads/books/80e3b2d66b4645d39fde7cd7891e81f8.jpg', 1);
insert into book (title, author_id, genre_id, publisher_id, isbn, pub_year, pages, description, price, orig_price, stock, badge, cover_color, spine_color, image_path, is_featured) values ('Becoming', 8, 5, 8, '978-1-5247-6313-8', 2018, 448, 'Michelle Obama chronicles her journey from the South Side of Chicago to the White House - and her search for her own voice.', 589, 750, 7, 'Bestseller', '#4e2a1a', '#3e1a0a', 'uploads/books/9c397feee1894c3bb06a297cf4e0e11b.jpg', 1);
insert into book (title, author_id, genre_id, publisher_id, isbn, pub_year, pages, description, price, orig_price, stock, badge, cover_color, spine_color, image_path, is_featured) values ('Gone Girl', 9, 3, 8, '978-0-307-58836-4', 2012, 422, 'On the morning of their fifth anniversary, Nick Dunne''s wife Amy goes missing. His account begins to crumble under media scrutiny.', 379, 499, 14, null, '#2e2e1a', '#1e1e0a', 'uploads/books/acce884371f847fb89fbe8aba86af3a4.jpg', 0);
insert into book (title, author_id, genre_id, publisher_id, isbn, pub_year, pages, description, price, orig_price, stock, badge, cover_color, spine_color, image_path, is_featured) values ('The Code Breaker', 10, 4, 9, '978-1-9821-1585-2', 2021, 560, 'The story of Jennifer Doudna and the CRISPR gene-editing revolution - and the ethical questions it raised.', 699, 899, 9, 'Award Winner', '#1e3e3e', '#0e2e2e', 'uploads/books/55012d79912c439a8a7aa6ff14e7417d.jpg', 0);
insert into book (title, author_id, genre_id, publisher_id, isbn, pub_year, pages, description, price, orig_price, stock, badge, cover_color, spine_color, image_path, is_featured) values ('The Power of Now', 11, 2, 10, '978-1-57731-480-6', 1997, 229, 'A guide to spiritual enlightenment exploring the power of present-moment awareness.', 279, 349, 22, null, '#3e3e1e', '#2e2e0e', 'uploads/books/2b55be1870dc48d7b04167ad35b3581a.jpg', 0);
insert into book (title, author_id, genre_id, publisher_id, isbn, pub_year, pages, description, price, orig_price, stock, badge, cover_color, spine_color, image_path, is_featured) values ('1984', 12, 1, 11, '978-0-451-52493-5', 1949, 328, 'Winston Smith lives in the totalitarian society of Oceania, where Big Brother controls everything - including memory and history.', 249, 299, 35, 'Classic', '#1a1a1a', '#0a0a0a', 'uploads/books/b6c5abc5a6e54799b370f5bd48ec2e7c.jpg', 0);

insert into promo_code (code, discount_pct, uses_left) values ('WELCOME10', 10, 500);
insert into promo_code (code, discount_pct, uses_left) values ('BOOKDAY20', 20, 200);
insert into promo_code (code, discount_pct, uses_left) values ('FOLIO15', 15, 300);

insert into customer (customer_name, email, phone) values ('Priya Nair', 'priya@example.com', '9876543210');
insert into orders (order_ref, customer_id, ship_address, ship_city, ship_state, ship_pincode, payment_mode, status) values ('FI-100001', 1, '12 Bandra West', 'Mumbai', 'Maharashtra', '400050', 'UPI', 'shipped');
insert into order_item (order_id, book_id, book_title, book_author, unit_price, qty)
select 1, b.book_id, b.title, a.author_name, 399, 1 from book b join author a on a.author_id = b.author_id where b.book_id = 1;
insert into order_item (order_id, book_id, book_title, book_author, unit_price, qty)
select 1, b.book_id, b.title, a.author_name, 499, 1 from book b join author a on a.author_id = b.author_id where b.book_id = 5;

insert into book_request (requester_name, email, phone, book_title, author_name, description, budget, ref_image, status) values ('Rahul Desai', 'rahul@example.com', '9988776655', 'The Wind-Up Bird Chronicle', 'Haruki Murakami', 'Looking for this Murakami novel in English hardcover if possible.', 'rs 800 - rs 1,200', null, 'pending');
insert into book_request (requester_name, email, phone, book_title, author_name, description, budget, ref_image, status) values ('Priya', 'priya@email.com', '8923611450', 'The Alchemist', 'Paulo Coelho', 'Brazilian author and one of the most translated writers in the world. A fable about a shepherd boy named Santiago who travels to Egypt in search of a treasure buried near the pyramids, discovering his "Personal Legend" along the way.', '400-700', 'uploads/requests/67d9481d5afe4002b62e24243717ce84.jpg', 'pending');

insert into review (book_id, reviewer_name, reviewer_email, rating, body, is_visible) values (3, 'Meera R.', 'meera@ex.com', 5, 'Required reading for anyone who makes decisions. Which is everyone.', 1);
insert into review (book_id, reviewer_name, reviewer_email, rating, body, is_visible) values (5, 'Kiran T.', 'kiran@ex.com', 5, 'Changed the way I think about history. Absolutely gripping.', 1);

commit;

create index idx_book_title      on book (title);
create index idx_book_author     on book (author_id);
create index idx_book_genre      on book (genre_id);
create index idx_item_book       on order_item (book_id);
create index idx_orders_customer on orders (customer_id);
create index idx_orders_status   on orders (status);
create index idx_review_book     on review (book_id, is_visible);

create or replace view v_book_catalog as
select b.book_id, b.title, a.author_name, g.genre_name, p.publisher_name,
       b.price, b.orig_price, b.stock, b.badge, b.is_featured,
       nvl(r.avg_rating, 0) as avg_rating, nvl(r.review_count, 0) as review_count
from book b
join author a on a.author_id = b.author_id
join genre g on g.genre_id = b.genre_id
left join publisher p on p.publisher_id = b.publisher_id
left join (select book_id, round(avg(rating), 1) as avg_rating, count(*) as review_count
           from review where is_visible = 1 group by book_id) r on r.book_id = b.book_id
where b.is_active = 1;

create or replace view v_order_summary as
select o.order_id, o.order_ref, c.customer_name, c.email, o.status, o.payment_mode, o.created_at,
       t.items, t.subtotal,
       round(t.subtotal * o.discount_pct / 100) as discount,
       case when t.subtotal >= 999 then 0 else 79 end as shipping,
       round(t.subtotal * 0.05) as tax,
       greatest(0, t.subtotal
                   + case when t.subtotal >= 999 then 0 else 79 end
                   + round(t.subtotal * 0.05)
                   - round(t.subtotal * o.discount_pct / 100)) as total
from orders o
join customer c on c.customer_id = o.customer_id
join (select order_id, sum(qty) as items, sum(unit_price * qty) as subtotal
      from order_item group by order_id) t on t.order_id = o.order_id;

create or replace view v_low_stock as
select b.book_id, b.title, a.author_name, b.stock
from book b
join author a on a.author_id = b.author_id
where b.is_active = 1 and b.stock <= 5;

create or replace view v_top_rated_books as
select book_id, title, author_name, avg_rating, review_count
from v_book_catalog
where review_count > 0;

create or replace procedure create_order (
    p_customer_name in varchar2,
    p_email         in varchar2,
    p_phone         in varchar2,
    p_address       in varchar2,
    p_city          in varchar2,
    p_state         in varchar2,
    p_pincode       in varchar2,
    p_payment_mode  in varchar2,
    p_promo_code    in varchar2,
    p_order_id      out number
) as
    v_customer_id customer.customer_id%type;
    v_promo_id    promo_code.promo_id%type := null;
    v_discount    promo_code.discount_pct%type := 0;
begin
    begin
        select customer_id into v_customer_id from customer where email = lower(p_email);
    exception
        when no_data_found then
            insert into customer (customer_name, email, phone)
            values (p_customer_name, lower(p_email), p_phone)
            returning customer_id into v_customer_id;
    end;

    if p_promo_code is not null then
        begin
            select promo_id, discount_pct into v_promo_id, v_discount
            from promo_code
            where code = upper(p_promo_code) and is_active = 1 and uses_left > 0
            for update;
        exception
            when no_data_found then
                raise_application_error(-20001, 'invalid or expired promo code');
        end;
        update promo_code set uses_left = uses_left - 1 where promo_id = v_promo_id;
    end if;

    insert into orders (order_ref, customer_id, promo_id, discount_pct,
                        ship_address, ship_city, ship_state, ship_pincode, payment_mode)
    values ('FI-' || seq_order_ref.nextval, v_customer_id, v_promo_id, v_discount,
            p_address, p_city, p_state, p_pincode, upper(p_payment_mode))
    returning order_id into p_order_id;
end;
/

create or replace procedure add_order_item (
    p_order_id in number,
    p_book_id  in number,
    p_qty      in number
) as
    v_price  book.price%type;
    v_stock  book.stock%type;
    v_title  book.title%type;
    v_author author.author_name%type;
begin
    begin
        select b.price, b.stock, b.title, a.author_name
        into v_price, v_stock, v_title, v_author
        from book b
        join author a on a.author_id = b.author_id
        where b.book_id = p_book_id and b.is_active = 1
        for update of b.stock;
    exception
        when no_data_found then
            raise_application_error(-20002, 'book not available');
    end;

    if v_stock < p_qty then
        raise_application_error(-20003, 'insufficient stock');
    end if;

    insert into order_item (order_id, book_id, book_title, book_author, unit_price, qty)
    values (p_order_id, p_book_id, v_title, v_author, v_price, p_qty);
end;
/

create or replace function fn_order_total (p_order_id in number) return number as
    v_total number;
begin
    select total into v_total from v_order_summary where order_id = p_order_id;
    return v_total;
exception
    when no_data_found then
        return null;
end;
/

create or replace trigger trg_order_item_stock
after insert on order_item
for each row
begin
    update book set stock = stock - :new.qty where book_id = :new.book_id;
end;
/

create or replace trigger trg_order_cancel_restock
after update of status on orders
for each row
when (new.status = 'cancelled' and old.status <> 'cancelled')
begin
    for r in (select book_id, qty from order_item where order_id = :new.order_id) loop
        update book set stock = stock + r.qty where book_id = r.book_id;
    end loop;
end;
/

create or replace trigger trg_book_price_audit
after update of price on book
for each row
when (old.price <> new.price)
begin
    insert into book_price_audit (book_id, old_price, new_price)
    values (:old.book_id, :old.price, :new.price);
end;
/

create or replace trigger trg_promo_deactivate
before update of uses_left on promo_code
for each row
when (new.uses_left = 0)
begin
    :new.is_active := 0;
end;
/
