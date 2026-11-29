alter session set container = xepdb1;

create user folioink identified by folioink quota unlimited on users;

grant create session, create table, create view, create sequence, create procedure, create trigger to folioink;
