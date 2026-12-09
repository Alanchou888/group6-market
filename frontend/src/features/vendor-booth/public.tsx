import { useState } from "react"
import { Link, useParams } from "react-router-dom"
import { query } from "../../shared/api"
import { useResource } from "../../shared/hooks"
import { Section } from "../../shared/layout"
import type { Page } from "../../shared/types"
import { BackLink, Empty, Field, FilterPanel, PageHeading, Pager, Result, SearchBar, Select } from "../../shared/ui"
import type { Product, VendorPublic } from "./types"
import { money, useCategories } from "./ui"

export function VendorDirectory() {
  const [q, setQuery] = useState("")
  const [page, setPage] = useState(1)
  const vendors = useResource<Page<VendorPublic>>(`/vendors${query({ q, page })}`)
  return <div className="content-wrap search-page">
    <PageHeading title="攤商品牌" detail="認識在集日擺攤的品牌與他們的商品。"/>
    <FilterPanel><SearchBar placeholder="品牌名稱或介紹" value={q} onChange={value => { setQuery(value); setPage(1) }}/></FilterPanel>
    <Result resource={vendors}>{data => <>
      {data.items.length ? <div className="brand-grid">{data.items.map(vendor => <article key={vendor.vendor_id} className="panel brand-card">
        <h2><Link className="table-link" to={`/vendors/${vendor.vendor_id}`}>{vendor.brand_name}</Link></h2>
        {vendor.description && <p className="muted">{vendor.description}</p>}
      </article>)}</div> : <Empty title="找不到符合條件的品牌。"/>}
      <Pager page={data.page} pageSize={data.page_size} total={data.total} onChange={setPage}/>
    </>}</Result>
  </div>
}

export function VendorPublicDetail() {
  const { vendorId } = useParams()
  const [category, setCategory] = useState("")
  const [page, setPage] = useState(1)
  const vendor = useResource<VendorPublic>(`/vendors/${vendorId}`)
  const categories = useCategories()
  const products = useResource<Page<Product>>(`/products${query({ vendor_id: vendorId, category_id: category, page })}`)
  return <div className="content-wrap detail-page">
    <BackLink to="/vendors">攤商品牌</BackLink>
    <Result resource={vendor}>{data => <>
      <PageHeading title={data.brand_name}/>
      {data.description && <p className="description">{data.description}</p>}
      <Section title="商品" action={<Field label="分類"><Select value={category} onChange={event => { setCategory(event.target.value); setPage(1) }}>
        <option value="">全部分類</option>
        {categories.data?.items.map(item => <option key={item.category_id} value={item.category_id}>{item.category_name}</option>)}
      </Select></Field>}>
        <Result resource={products}>{list => <>
          {list.items.length ? <div className="brand-grid">{list.items.map(product => <article key={product.product_id} className="panel brand-card">
            <span className="muted">{product.category_name}</span>
            <h3>{product.product_name}</h3>
            {product.description && <p>{product.description}</p>}
            <p><strong>{money(product.base_price)}</strong> <span className="muted">參考售價</span></p>
          </article>)}</div> : <Empty title="這個品牌目前沒有上架商品。"/>}
          <Pager page={list.page} pageSize={list.page_size} total={list.total} onChange={setPage}/>
        </>}</Result>
      </Section>
    </>}</Result>
  </div>
}

/** 公開市集頁的「參展攤商」入口，C 可在同區塊延伸庫存與下單。 */
export function MarketExhibitors({ marketId }: { marketId: number }) {
  const vendors = useResource<Page<VendorPublic>>(`/vendors${query({ market_id: marketId, page_size: 100 })}`)
  return <Section title="參展攤商"><Result resource={vendors}>{data => data.items.length
    ? <div className="exhibitor-list">{data.items.map(vendor => <Link key={vendor.vendor_id} to={`/vendors/${vendor.vendor_id}`}>{vendor.brand_name}</Link>)}</div>
    : <Empty title="攤位分配完成後會公布參展攤商。"/>}</Result></Section>
}
