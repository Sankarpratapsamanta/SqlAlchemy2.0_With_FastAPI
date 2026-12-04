from sqlalchemy import select,and_,or_,not_,func,insert,update,delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.models.post import Post
from app.schemas.user import UserCreate,UserUpdate,UserResponse,UserUpdateBulk
from sqlalchemy.orm import joinedload,selectinload,contains_eager,aliased



async def create_user(db:AsyncSession,user_data:UserCreate):
    new_user = User(
        name=user_data.name,
        email=user_data.email,
        age=user_data.age,
        is_active=user_data.is_active
    )
    
    db.add(new_user)
    
    await db.commit()
    
    return new_user

async def get_all_users(db:AsyncSession):
    # Inner Query
    #.subquery()
    #scalar_subquery()
    
    # Rahul,user_id(3)-> 3 , 1- 200, 2-50 , 3-400
    # Roy ,user_id(4) -> 3 , 1- 300, 2-400, 3-500
    # Vivek, user_id(5) -> 0
    
    # 1-Inner Query
    # post_subquery = (select(Post.user_id).where(Post.views > 300))
    
    # outer_query = (select(User).where(User.id.in_(post_subquery)))
    # result = await db.scalars(outer_query)
    
    # return result.all()
    
    # 2-.subquery()
    
    # post_counts = select(Post.user_id,func.count(Post.id).label("total_count")).group_by(Post.user_id).subquery()
    
    # users = (select(User.name,post_counts.c.total_count).join(post_counts,User.id == post_counts.c.user_id).where(post_counts.c.total_count > 1))
    
    # result = await db.execute(users)
    # rows = result.all()
    # return [
    #     {
    #         "name":row.name,
    #         "total_count":row.total_count
    #     }
    #     for row in rows
    # ]
    
    # 3 - scalar_subquery()
    
    average_views = (select(func.avg(Post.views)).scalar_subquery())
    
    post = (select(Post).where(Post.views > average_views))
    
    res = await db.scalars(post)
    
    return res.all()
    
    

async def get_users(db:AsyncSession,search:str | None=None,min_age:int | None = None,max_age:int | None = None,is_active:bool | None = None,sort_by:str = "id",sort_order:str = "asc",page:int=0,page_size:int=10):
    # users = (select(User).order_by(User.id).offset(skip).limit(limit))
    
    filters=[]
    
    
    if search:
        search_term = f"%{search}%"
        
        filters.append(
            or_(
                User.name.ilike(search_term),
                User.email.ilike(search_term)
            )
        )
        
    if min_age is not None:
        filters.append(User.age >= min_age)
         
    if max_age is not None:
        filters.append(User.age <= max_age)
        
    if is_active is not None:
        filters.append(User.is_active.is_(is_active))
        
    count_users = (
        select(func.count())
        .select_from(User)
        .where(*filters)
    )
    
    total = await db.scalar(count_users)
    
    users = select(User).where(*filters)
    
    sort_columns={
        "id":User.id,
        "name":User.name,
        "age":User.age,
        "created_at":User.created_at
    }
    
    sort_column = sort_columns.get(sort_by,User.id)
    
    if sort_order == "desc":
        users = users.order_by(sort_column.desc())
    else:
        users = users.order_by(sort_column.asc())
        
    offset = (page - 1) * page_size
    
    users = users.offset(offset).limit(page_size)
    
    result = await db.scalars(users)
    
    return {
        "total":total or 0,
        "page":page,
        "page_size":page_size,
        "items":result.all()
    }
    
    
    
    
    result = await db.scalars(users)
    
    return result.all()

async def get_user(db:AsyncSession,user_id:int):
    return await db.get(User,user_id)

async def update_user(db:AsyncSession,user_id:int,user_data:UserUpdate):
    
    user = await db.get(User,user_id)
    
    if not user:
        return None
    
    update_data = user_data.model_dump(
        exclude_unset=True
    )
    
    for field ,value in update_data.items():
        if field == "email" and value is not None:
            value = str(value)
        setattr(user,field,value)
        
    
    await db.commit()
    
    return user


async def delete_user(db:AsyncSession,user:User):
    await db.delete(user)
    
    await db.commit()
    
    return True

async def bulk_create_users(db:AsyncSession,user_datas:list[UserCreate]):
    
    new_users = [
        user_data.model_dump()
        for user_data in user_datas
    ]
    
    try:
        users = insert(User).returning(User)
        
        result = await db.execute(users,new_users)
        
        inserted_users = result.scalars().all()
        
        await db.commit()
        return inserted_users
    except Exception as e:
        await db.rollback()
        raise e
    
    
async def bulk_create_users_batches(db:AsyncSession,user_datas:list[UserCreate],batch_size:int=100):
    
    try:
        for start in range(0,len(user_datas),batch_size):
            batch = user_datas[start:start+batch_size]
            await db.execute(insert(User),batch)
            
        await db.commit()
        
        return {
            "message":f"{len(user_datas)} users created successfully in batches of {batch_size}!"
        }
        
    except Exception as e:
        await db.rollback()
        raise e
    
    
async def bulk_update_users(db:AsyncSession,user_datas:list[UserUpdateBulk]):
    
    update_users = [
        user_data.model_dump()
        for user_data in user_datas
    ]
    
    try:
        users = update(User)
        
        result = await db.execute(users,update_users)
        
        await db.commit()
        
        return {
            "message":f"{len(user_datas)} users updated successfully!"
        }
    except Exception as e:
        await db.rollback()
        raise e
    
    
async def bulk_delete_users(db:AsyncSession,user_ids:list[int]):
    try:
        users = delete(User).where(User.id.in_(user_ids))
        
        result = await db.execute(users)
        
        await db.commit()
        
        return {
            "message":f"{result.rowcount} users deleted successfully!"
        }
    except Exception as e:
        await db.rollback()
        raise e
